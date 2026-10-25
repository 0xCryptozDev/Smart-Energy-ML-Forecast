# Dockerfile สำหรับ dev (docker-compose.yml service "frontend" ใช้ port 5173:5173)
FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host"]
