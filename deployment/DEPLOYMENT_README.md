# Production Deployment Manual — Jadeed Al Jazeera CRM

This manual outlines the production deployment procedure for Jadeed Al Jazeera Egg Trading LLC CRM on an Ubuntu/Debian Linux virtual machine using Docker, Gunicorn, PostgreSQL, and Nginx.

---

## 1. System Requirements

- **OS**: Ubuntu 22.04 LTS / 24.04 LTS or Debian 12
- **Compute**: Minimum 2 vCPUs, 4 GB RAM (8 GB recommended)
- **Storage**: Minimum 40 GB SSD
- **Network**: Static IPv4 address with DNS records pointing to:
  - `crm.jadeedaljazeera.ae` (Frontend Single Page Application)
  - `api.jadeedaljazeera.ae` (Backend Django REST Framework API, optional if unified behind reverse proxy)

---

## 2. Server Preparation

```bash
# Update packages
sudo apt update && sudo apt upgrade -y

# Install Docker and Docker Compose Plugin
sudo apt install -y ca-certificates curl gnupg lsb-release
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Add deploy user to docker group
sudo usermod -aG docker $USER
```

---

## 3. Clone and Environment Configuration

```bash
# Clone repository to deployment directory
git clone <GIT_REPOSITORY_URL> /opt/jadeed_crm
cd /opt/jadeed_crm/deployment

# Initialize production environment file
cp .env.production.template .env
chmod 600 .env

# Generate a secure secret key:
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Edit `.env` using `nano .env` and update:
- `SECRET_KEY`: Set to the generated 50-character string.
- `DB_PASSWORD`: Set a strong PostgreSQL password.
- `ALLOWED_HOSTS`: Set to your production domains.
- `CORS_ALLOWED_ORIGINS` & `CSRF_TRUSTED_ORIGINS`: Set to your frontend URL.

---

## 4. Launch Stack with Docker Compose

Build and launch the containers:

```bash
cd /opt/jadeed_crm/deployment
docker compose -f docker-compose.prod.yml up -d --build
```

Monitor initialization logs:
```bash
docker compose -f docker-compose.prod.yml logs -f backend
```

Once the database migration and static asset collection complete, create the initial owner/admin account:

```bash
docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
```

Alternatively, initialize default roles and test fixtures:
```bash
docker compose -f docker-compose.prod.yml exec backend python manage.py seed_day7_closings
```

---

## 5. SSL/TLS Certificate with Let's Encrypt Certbot

On the host machine:

```bash
sudo apt install -y certbot

# Request certificates for domain
sudo certbot certonly --standalone -d crm.jadeedaljazeera.ae -d api.jadeedaljazeera.ae

# Link certificates into nginx volume or update nginx configuration with SSL directives:
# ssl_certificate /etc/letsencrypt/live/crm.jadeedaljazeera.ae/fullchain.pem;
# ssl_certificate_key /etc/letsencrypt/live/crm.jadeedaljazeera.ae/privkey.pem;
```

---

## 6. Post-Deployment Verification (Smoke Test)

1. **Health Check**:
   ```bash
   curl -I https://crm.jadeedaljazeera.ae/healthz
   # Expect HTTP 200 OK
   ```
2. **API Endpoint Test**:
   ```bash
   curl -I https://crm.jadeedaljazeera.ae/api/v1/auth/me/
   # Expect HTTP 401 Unauthorized (proves API is running and protected)
   ```
3. **Frontend Application**:
   Navigate to `https://crm.jadeedaljazeera.ae` in your browser.
   - Verify login screen loads cleanly.
   - Log in as Owner or Manager.
   - Check Owner Dashboard metrics, Daily Closings route, and invoice generation.
