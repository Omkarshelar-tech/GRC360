import uuid

from app.api.deps import PermissionChecker, get_current_user, get_db
from app.models.membership import Membership
from app.models.organization import Organization
from app.models.user import User
from app.schemas.membership import (
    MembershipCreate,
    MembershipResponse,
    MembershipRoleUpdate,
)
from app.schemas.organization import OrganizationCreate, OrganizationResponse
from app.services.audit import AuditAction, log_audit_event
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

router = APIRouter()

@router.post("/", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    org_in: OrganizationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Organization:
    # Check duplicate slug
    existing_org = db.query(Organization).filter(Organization.slug == org_in.slug).first()
    if existing_org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Organization slug already exists"
        )

    with db.begin_nested():
        # Create Organization
        org = Organization(
            name=org_in.name,
            slug=org_in.slug,
            is_active=True
        )
        db.add(org)
        db.flush() # populate org.id

        # Create OWNER membership automatically
        membership = Membership(
            user_id=current_user.id,
            organization_id=org.id,
            role="OWNER"
        )
        db.add(membership)

        # Log audit
        log_audit_event(
            db=db,
            action=AuditAction.ORGANIZATION_CREATED,
            resource_type="organization",
            resource_id=org.id,
            organization_id=org.id,
            actor_user_id=current_user.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            context_metadata={"slug": org.slug}
        )
    db.commit()
    db.refresh(org)
    return org

@router.get("/", response_model=list[OrganizationResponse])
def list_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> list[Organization]:
    # Query organizations user has membership in
    orgs = db.query(Organization).join(
        Membership, Membership.organization_id == Organization.id
    ).filter(Membership.user_id == current_user.id).all()
    return orgs

@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: uuid.UUID,
    db: Session = Depends(get_db),
    # require_membership will enforce strict tenant isolation and verify current_user is a member
    _membership: Membership = Depends(PermissionChecker())
) -> Organization:
    org = db.query(Organization).filter(Organization.id == organization_id).first()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    return org

@router.post("/{organization_id}/memberships", response_model=MembershipResponse, status_code=status.HTTP_201_CREATED)
def add_member(
    organization_id: uuid.UUID,
    member_in: MembershipCreate,
    request: Request,
    db: Session = Depends(get_db),
    # Restrict to ADMIN or OWNER role in target organization
    current_membership: Membership = Depends(PermissionChecker(role_at_least="ADMIN"))
) -> Membership:
    # Check if target user exists
    target_user = db.query(User).filter(User.id == member_in.user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User to add not found"
        )

    # Check duplicate membership
    existing_membership = db.query(Membership).filter(
        Membership.user_id == member_in.user_id,
        Membership.organization_id == organization_id
    ).first()
    if existing_membership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already a member of this organization"
        )

    with db.begin_nested():
        membership = Membership(
            user_id=member_in.user_id,
            organization_id=organization_id,
            role=member_in.role
        )
        db.add(membership)
        db.flush()

        # Log audit
        log_audit_event(
            db=db,
            action=AuditAction.MEMBER_ADDED,
            resource_type="membership",
            resource_id=membership.id,
            organization_id=organization_id,
            actor_user_id=current_membership.user_id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            context_metadata={"added_user_id": str(member_in.user_id), "role": member_in.role}
        )
    db.commit()
    db.refresh(membership)
    return membership

@router.put("/{organization_id}/memberships/{membership_id}", response_model=MembershipResponse)
def update_member_role(
    organization_id: uuid.UUID,
    membership_id: uuid.UUID,
    role_update: MembershipRoleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_membership: Membership = Depends(PermissionChecker(role_at_least="ADMIN"))
) -> Membership:
    membership = db.query(Membership).filter(
        Membership.id == membership_id,
        Membership.organization_id == organization_id
    ).first()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership record not found in this organization"
        )

    old_role = membership.role
    with db.begin_nested():
        membership.role = role_update.role

        # Log audit
        log_audit_event(
            db=db,
            action=AuditAction.MEMBER_ROLE_CHANGED,
            resource_type="membership",
            resource_id=membership.id,
            organization_id=organization_id,
            actor_user_id=current_membership.user_id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            context_metadata={
                "target_user_id": str(membership.user_id),
                "old_role": old_role,
                "new_role": role_update.role
            }
        )
    db.commit()
    db.refresh(membership)
    return membership

@router.delete("/{organization_id}/memberships/{membership_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    organization_id: uuid.UUID,
    membership_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_membership: Membership = Depends(PermissionChecker(role_at_least="ADMIN"))
) -> None:
    membership = db.query(Membership).filter(
        Membership.id == membership_id,
        Membership.organization_id == organization_id
    ).first()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership record not found in this organization"
        )

    # Check if they are trying to delete the OWNER membership (not allowed unless another owner exists)
    if membership.role == "OWNER":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete organization OWNER membership"
        )

    with db.begin_nested():
        # Log audit
        log_audit_event(
            db=db,
            action=AuditAction.MEMBER_REMOVED,
            resource_type="membership",
            resource_id=membership.id,
            organization_id=organization_id,
            actor_user_id=current_membership.user_id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            context_metadata={"removed_user_id": str(membership.user_id)}
        )
        db.delete(membership)
    db.commit()
    return
