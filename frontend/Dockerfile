FROM node:22-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

ARG VITE_DJANGO_API_URL=
ARG VITE_FLASK_API_URL=
ARG VITE_APP_MODE=all
ENV VITE_DJANGO_API_URL=$VITE_DJANGO_API_URL
ENV VITE_FLASK_API_URL=$VITE_FLASK_API_URL
ENV VITE_APP_MODE=$VITE_APP_MODE

RUN npm run build

FROM nginx:1.27-alpine AS runner
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]