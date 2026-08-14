import uuid
from typing import Any

from app.models.audit import AuditLog
from app.models.membership import Membership
from app.services.audit import AuditAction
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def create_user_and_login(client: TestClient, email: str) -> tuple[dict[str, Any], str]:
    # Register
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "secure_password_12_chars", "full_name": "Test User"}
    )
    user_data = reg_res.json()
    # Login
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "secure_password_12_chars"}
    )
    return user_data, res.json()["access_token"]

def test_organization_creation_and_membership_listing(client: TestClient, db: Session) -> None:
    # Login Owner
    login_data, token = create_user_and_login(client, "owner@org.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create Organization
    res = client.post(
        "/api/v1/organizations/",
        json={"name": "Acme GRC", "slug": "acme-grc"},
        headers=headers
    )
    assert res.status_code == 201
    org_data = res.json()
    assert org_data["name"] == "Acme GRC"
    org_id = uuid.UUID(org_data["id"])

    # Verify owner membership was created automatically
    db_membership = db.query(Membership).filter(
        Membership.organization_id == org_id
    ).first()
    assert db_membership is not None
    assert db_membership.role == "OWNER"

    # Verify organization listing
    list_res = client.get("/api/v1/organizations/", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["slug"] == "acme-grc"

    # Verify audit log contains ORGANIZATION_CREATED
    audit = db.query(AuditLog).filter(AuditLog.action == AuditAction.ORGANIZATION_CREATED).first()
    assert audit is not None
    assert audit.organization_id == org_id

def test_tenant_isolation_idor_prevention(client: TestClient) -> None:
    # 1. User A (Owner of Org A)
    _, token_a = create_user_and_login(client, "usera@org.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    res_a = client.post(
        "/api/v1/organizations/",
        json={"name": "Org A", "slug": "org-a"},
        headers=headers_a
    )
    org_a_id = res_a.json()["id"]

    # 2. User B (Owner of Org B)
    _, token_b = create_user_and_login(client, "userb@org.com")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    res_b = client.post(
        "/api/v1/organizations/",
        json={"name": "Org B", "slug": "org-b"},
        headers=headers_b
    )
    org_b_id = res_b.json()["id"]

    # User B attempts to access Org A details (should fail with 403 - Not a member)
    res_b_access_a = client.get(f"/api/v1/organizations/{org_a_id}", headers=headers_b)
    assert res_b_access_a.status_code == 403

    # User A attempts to access Org B details (should fail with 403)
    res_a_access_b = client.get(f"/api/v1/organizations/{org_b_id}", headers=headers_a)
    assert res_a_access_b.status_code == 403

def test_rbac_member_management_permissions(client: TestClient, db: Session) -> None:
    # Create members
    _, token_owner = create_user_and_login(client, "rbac-owner@org.com")
    owner_headers = {"Authorization": f"Bearer {token_owner}"}

    user_admin, _ = create_user_and_login(client, "rbac-admin@org.com")
    user_viewer, _ = create_user_and_login(client, "rbac-viewer@org.com")
    user_new, _ = create_user_and_login(client, "rbac-new@org.com")

    # Owner creates Org
    res_org = client.post(
        "/api/v1/organizations/",
        json={"name": "RBAC Org", "slug": "rbac-org"},
        headers=owner_headers
    )
    org_id = res_org.json()["id"]

    # Owner adds Admin
    res_add_admin = client.post(
        f"/api/v1/organizations/{org_id}/memberships",
        json={"user_id": user_admin["id"], "role": "ADMIN"},
        headers=owner_headers
    )
    assert res_add_admin.status_code == 201

    # Owner adds Viewer
    res_add_viewer = client.post(
        f"/api/v1/organizations/{org_id}/memberships",
        json={"user_id": user_viewer["id"], "role": "VIEWER"},
        headers=owner_headers
    )
    assert res_add_viewer.status_code == 201
    membership_viewer_id = res_add_viewer.json()["id"]

    # Log in Admin
    _, token_admin = create_user_and_login(client, "rbac-admin@org.com")
    admin_headers = {"Authorization": f"Bearer {token_admin}"}

    # Admin adds New User (should succeed - ADMIN is allowed to add members)
    res_admin_add = client.post(
        f"/api/v1/organizations/{org_id}/memberships",
        json={"user_id": user_new["id"], "role": "ANALYST"},
        headers=admin_headers
    )
    assert res_admin_add.status_code == 201

    # Log in Viewer
    _, token_viewer = create_user_and_login(client, "rbac-viewer@org.com")
    viewer_headers = {"Authorization": f"Bearer {token_viewer}"}

    # Viewer attempts to delete Admin (should fail - VIEWER has insufficient permissions)
    res_viewer_delete = client.delete(
        f"/api/v1/organizations/{org_id}/memberships/{membership_viewer_id}",
        headers=viewer_headers
    )
    assert res_viewer_delete.status_code == 403

    # Viewer attempts to update role (should fail)
    res_viewer_update = client.put(
        f"/api/v1/organizations/{org_id}/memberships/{membership_viewer_id}",
        json={"role": "ADMIN"},
        headers=viewer_headers
    )
    assert res_viewer_update.status_code == 403

    # Owner deletes Viewer (should succeed)
    res_owner_delete = client.delete(
        f"/api/v1/organizations/{org_id}/memberships/{membership_viewer_id}",
        headers=owner_headers
    )
    assert res_owner_delete.status_code == 204

    # Verify Audit log captures member operations
    audit_add = db.query(AuditLog).filter(AuditLog.action == AuditAction.MEMBER_ADDED).first()
    assert audit_add is not None

    audit_remove = db.query(AuditLog).filter(AuditLog.action == AuditAction.MEMBER_REMOVED).first()
    assert audit_remove is not None
