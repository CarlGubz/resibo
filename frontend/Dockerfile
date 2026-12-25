# Only for practice mode on your own computer. On AWS the website is plain files in S3.
FROM node:22-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY . .
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
