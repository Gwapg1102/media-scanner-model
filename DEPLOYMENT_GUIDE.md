# 🚀 Deploying Your Content Safety API on DigitalOcean

## Overview

Your model (`best_model.h5`) will be wrapped in a **FastAPI** server, containerized with **Docker**, and deployed on a **DigitalOcean Droplet**. You'll then test it via **Postman**.

---

## 📁 Files Provided

| File | Purpose |
|------|---------|
| `app.py` | FastAPI server with `/predict` and `/predict/batch` endpoints |
| `Dockerfile` | Containerizes the app |
| `requirements.txt` | Python dependencies for the server |

---

## Step 1 — Prepare Your Local Files

Organize your project folder like this:

```
deployment/
├── app.py
├── Dockerfile
├── requirements.txt
└── models/
    └── best_model.h5     ← copy your model here
```

---

## Step 2 — Create a DigitalOcean Droplet

1. Log in to [cloud.digitalocean.com](https://cloud.digitalocean.com)
2. Click **Create → Droplets**
3. Choose these settings:
   - **Image:** Ubuntu 24.04 LTS
   - **Size:** Basic → **Regular** → **4 GB RAM / 2 vCPUs** ($24/mo) — minimum for TensorFlow
   - **Region:** Choose closest to you
   - **Authentication:** Add your SSH key (recommended) or set a root password
4. Click **Create Droplet**
5. Note your Droplet's **IP address** (e.g., `165.22.100.50`)

---

## Step 3 — Install Docker on the Droplet

SSH into your droplet:

```bash
ssh root@YOUR_DROPLET_IP
```

Then run:

```bash
# Update system
apt-get update && apt-get upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Verify Docker works
docker --version
```

---

## Step 4 — Upload Your Files to the Droplet

From your **local machine**, upload the deployment folder:

```bash
# Upload all deployment files
scp -r ./deployment/ root@YOUR_DROPLET_IP:/app/

# Verify files arrived
ssh root@YOUR_DROPLET_IP "ls -la /app/"
```

---

## Step 5 — Build and Run the Docker Container

SSH into your droplet and run:

```bash
cd /app

# Build the Docker image (takes 5-10 minutes first time)
docker build -t content-safety-api .

# Run the container
docker run -d \
  --name safety-api \
  -p 8000:8000 \
  --restart unless-stopped \
  content-safety-api

# Check it's running
docker ps

# View logs
docker logs safety-api
```

✅ Your API is now live at: `http://YOUR_DROPLET_IP:8000`

---

## Step 6 — Open the Firewall Port

In DigitalOcean dashboard:
1. Go to **Networking → Firewalls**
2. Create a new firewall (or edit your Droplet's firewall)
3. Add **Inbound Rule:**
   - Type: Custom TCP
   - Port: `8000`
   - Sources: All IPv4, All IPv6
4. Apply to your Droplet

Or via SSH:
```bash
ufw allow 8000/tcp
ufw enable
```

---

## Step 7 — Test with Postman

### A. Health Check

| Field | Value |
|-------|-------|
| Method | `GET` |
| URL | `http://YOUR_DROPLET_IP:8000/health` |

Expected response:
```json
{
  "status": "healthy",
  "model_loaded": true
}
```

---

### B. Single Image Prediction

| Field | Value |
|-------|-------|
| Method | `POST` |
| URL | `http://YOUR_DROPLET_IP:8000/predict` |

**In Postman:**
1. Go to **Body** tab
2. Select **form-data**
3. Add key: `file` → Change type dropdown from "Text" to **File**
4. Click **Select Files** and choose your test image
5. Hit **Send**

Expected response:
```json
{
  "filename": "test.jpg",
  "predicted_class": "neutral",
  "confidence": 0.9923,
  "safety": {
    "status": "SAFE",
    "action": "allow",
    "message": "Content is appropriate"
  },
  "all_scores": {
    "drawings": 0.0012,
    "hentai": 0.0001,
    "neutral": 0.9923,
    "porn": 0.0034,
    "sexy": 0.0030
  }
}
```

---

### C. Batch Prediction (up to 10 images)

| Field | Value |
|-------|-------|
| Method | `POST` |
| URL | `http://YOUR_DROPLET_IP:8000/predict/batch` |

**In Postman:**
1. Go to **Body** → **form-data**
2. Add multiple rows all with key: `files` → type **File**
3. Each row gets one image
4. Hit **Send**

Expected response:
```json
{
  "total": 3,
  "safe_count": 2,
  "unsafe_count": 1,
  "results": [
    {
      "filename": "image1.jpg",
      "predicted_class": "neutral",
      "confidence": 0.99,
      "safety": { "status": "SAFE", "action": "allow", "message": "..." }
    },
    ...
  ]
}
```

---

### D. Interactive API Docs

Open in browser: `http://YOUR_DROPLET_IP:8000/docs`

This gives you a full Swagger UI to test all endpoints without Postman.

---

## 🔄 Updating the Model

To deploy a new model version:

```bash
# On your local machine — copy new model to droplet
scp ./models/best_model.h5 root@YOUR_DROPLET_IP:/app/models/

# On the droplet — rebuild and restart
cd /app
docker build -t content-safety-api .
docker stop safety-api && docker rm safety-api
docker run -d --name safety-api -p 8000:8000 --restart unless-stopped content-safety-api
```

---

## 🛠️ Useful Docker Commands

```bash
# View running containers
docker ps

# View logs (live)
docker logs -f safety-api

# Stop the API
docker stop safety-api

# Restart the API
docker restart safety-api

# Check resource usage
docker stats safety-api
```

---

## 🔐 Optional: Add HTTPS with Nginx (Recommended for Production)

```bash
# Install Nginx and Certbot
apt install nginx certbot python3-certbot-nginx -y

# Point a domain to your Droplet IP in your DNS settings, then:
certbot --nginx -d yourdomain.com

# Update Nginx config to proxy to port 8000
```

---

## API Endpoints Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API info |
| `/health` | GET | Health check |
| `/predict` | POST | Single image prediction |
| `/predict/batch` | POST | Batch prediction (up to 10 images) |
| `/docs` | GET | Swagger UI |

---

## Safety Status Reference

| Status | Meaning | Triggered When |
|--------|---------|----------------|
| `SAFE` | Content is appropriate | neutral > 60% confidence |
| `WARNING` | Potentially inappropriate | sexy > 40% confidence |
| `BLOCKED` | Explicit content detected | porn/hentai > 30% confidence |
| `REVIEW` | Uncertain — needs review | All other cases |
