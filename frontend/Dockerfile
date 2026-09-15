FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG API_INTERNAL_URL=http://backend:8000
ENV API_INTERNAL_URL=$API_INTERNAL_URL
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV HOSTNAME=0.0.0.0
ENV PORT=3000
RUN addgroup -S -g 10001 ecg && adduser -S -u 10001 -G ecg ecg
COPY --from=build --chown=ecg:ecg /app/.next/standalone ./
COPY --from=build --chown=ecg:ecg /app/.next/static ./.next/static
COPY --from=build --chown=ecg:ecg /app/public ./public
USER ecg
EXPOSE 3000
CMD ["node", "server.js"]
