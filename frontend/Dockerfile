FROM node:22-alpine

# Install pnpm
RUN npm install -g pnpm@11.21.0

WORKDIR /app

# Ensure we have permissions for non-root user 'node'
RUN chown -R node:node /app

# Switch to non-root user
USER node

# Copy package configurations and workspace rules
COPY --chown=node:node package.json pnpm-lock.yaml pnpm-workspace.yaml ./

# Install dependencies including esbuild approval
RUN pnpm install --frozen-lockfile

# Copy source files
COPY --chown=node:node index.html tsconfig.json vite.config.ts ./
COPY --chown=node:node src ./src

EXPOSE 5173

# Health check using node's built-in http module
HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=3 \
  CMD ["node", "-e", "require('http').get('http://localhost:5173', (res) => res.statusCode === 200 ? process.exit(0) : process.exit(1))"]

CMD ["pnpm", "run", "dev"]
