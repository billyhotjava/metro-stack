FROM nginx:stable-alpine

RUN rm -f /etc/nginx/conf.d/default.conf \
    && mkdir -p /usr/share/nginx/html

COPY source/dts-mlops-webapp/ /usr/share/nginx/html/

RUN cat > /etc/nginx/conf.d/default.conf <<'NGINX'
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }
}
NGINX

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
