# Passage

A peer-to-peer marketplace for buying and selling good things, with real-time
chat, secure Stripe checkout, and seller payouts in one place.

## Features

- Browse a wide range of items available for purchase.
- View detailed information about each item.
- Chat feature to talk with sellers.
- Manage your own items for sale through a user dashboard.
- Categorize items for better organization and searchability.

## Installation (Dockerized Setup)

This project includes a Dockerized setup for simplified deployment and development.

### Prerequisites

- [Docker](https://www.docker.com/) installed on your system.

### Steps

1. Clone the repository:
   ```bash
   git clone https://github.com/Ali-Akeem/online-marketplace.git
   cd online-marketplace
   ```

2. Create your local environment file and fill in real Stripe test keys
   (see `.env.example` for where to get each value):
   ```bash
   cp .env.example .env
   ```
   The app will not start without this file - `web`, `daphne`, and `celery`
   all read Stripe credentials from it via `python-decouple`.

3. Generate a local TLS key/cert pair for Nginx (not committed to the repo -
   `Puddle/ssl/alizon.crt` is a placeholder that gets overwritten):
   ```bash
   openssl req -x509 -nodes -newkey rsa:2048 \
     -keyout Puddle/ssl/alizon.key \
     -out Puddle/ssl/alizon.crt \
     -days 3650 \
     -subj "/CN=*.alizon.com" \
     -addext "subjectAltName=DNS:*.alizon.com,DNS:alizon.com,DNS:localhost,IP:127.0.0.1"
   ```

4. Build and start the Docker containers:
   ```bash
   docker-compose up --build
   ```

   This will:
   - Start the PostgreSQL database container (`db`).
   - Start the Redis container (`cache`).
   - Build and run the Django application (`web`).
   - Start the Daphne server for ASGI (`daphne`).
   - Configure Nginx for reverse proxying (`nginx`).

5. Open your browser and navigate to `https://127.0.0.1/` to see the
   application in action. Nginx serves over HTTPS only (it redirects HTTP to
   HTTPS) using a self-signed certificate, so your browser will show a
   security warning the first time - that's expected for local development;
   proceed past it (e.g. "Advanced > Proceed" in Chrome).

6. Apply database migrations (if not already applied) - `manage.py` lives in
   `Puddle/`, so run it from there inside the container:
   ```bash
   docker-compose exec -w /code/Puddle web python manage.py migrate
   ```

7. Create a superuser (admin account):
   ```bash
   docker-compose exec -w /code/Puddle web python manage.py createsuperuser
   ```

## Docker Services

- **db**: PostgreSQL database service.
- **cache**: Redis service for caching.
- **web**: Django application running with uWSGI.
- **daphne**: Service for handling ASGI requests.
- **nginx**: Reverse proxy for web and daphne.

## Development (Local Setup)

If you prefer not to use Docker, you can set up the application manually:

1. Set up a virtual environment and install dependencies:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. Create your local environment file (see `.env.example` for where to get
   each value):
   ```bash
   cp .env.example .env
   ```

3. `manage.py` lives in `Puddle/`, and the settings module must be specified
   explicitly (`django_project/settings/__init__.py` is intentionally empty).
   From the repo root:
   ```bash
   export DJANGO_SETTINGS_MODULE=django_project.settings.local
   cd Puddle
   python manage.py migrate
   ```

4. Run the development server:
   ```bash
   python manage.py runserver
   ```

5. Open your browser and navigate to `http://127.0.0.1:8000/` to see the application in action.

## Contributing

Contributions are welcome! Please fork the repository and create a pull request with your changes.

## License

This project does not currently have a license.

## Contact

For any inquiries, please contact [Ali-Akeem](https://github.com/Ali-Akeem).

