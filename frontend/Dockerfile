# VidSafe Frontend — Next.js Multi-Stage Production Build
# Build: docker build -t vidsafe-frontend ./frontend
# Run:   docker run -p 3000:3000 --env-file .env.frontend vidsafe-frontend

# --- Stage 1: Install deps + build ---
FROM node:20-alpine AS builder

LABEL maintainer="aiwithdhruv" \
      service="vidsafe-frontend" \
      description="VidSafe Next.js moderation dashboard"

WORKDIR /app

# Install deps first (cache layer)
COPY package*.json ./
RUN npm ci

# Copy source and build
COPY . .

# Build-time env vars (NEXT_PUBLIC_* are inlined at build)
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_SUPABASE_URL
ARG NEXT_PUBLIC_SUPABASE_ANON_KEY
ARG NEXT_PUBLIC_APP_ENV=production

ENV NEXT_TELEMETRY_DISABLED=1

RUN npm run build

# --- Stage 2: Production runner (minimal image) ---
FROM node:20-alpine AS runner

WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

# Non-root user
RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 nextjs

# Copy only what's needed to run
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs

EXPOSE 3000

ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:3000/ || exit 1

# Use standalone output if available, fallback to npm start
CMD ["node", "server.js"]
