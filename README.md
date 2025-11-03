# Blockchain-Based Decentralized Election Voting System

A secure, transparent, and tamper-proof voting application built with Flask and Python, powered by blockchain technology.

## Features

- 🔐 **Secure Authentication**: User registration and login system
- ⛓️ **Blockchain Technology**: All votes are stored on an immutable blockchain
- 🗳️ **Election Management**: Create and manage multiple elections (Admin only)
- 📊 **Real-time Results**: View election results with visual vote counts
- 👤 **Multi-user Support**: Support for multiple voters and admin accounts
- 🔍 **Transparency**: All votes are publicly verifiable on the blockchain
- 🎨 **Modern UI**: Beautiful, responsive web interface

## Technology Stack

- **Backend**: Flask (Python)
- **Database**: SQLite (via SQLAlchemy)
- **Blockchain**: Custom Python implementation with Proof of Work
- **Frontend**: Bootstrap 5, HTML5, JavaScript

## Installation

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)

### Setup Steps

1. **Clone or navigate to the project directory**
   ```bash
   cd votingapp
   ```

2. **Create a virtual environment (recommended)**
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**
   
   On Windows:
   ```bash
   venv\Scripts\activate
   ```
   
   On macOS/Linux:
   ```bash
   source venv/bin/activate
   ```

4. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run the application**
   ```bash
   python app.py
   ```

6. **Access the application**
   - Open your browser and navigate to: `http://localhost:5000`

## Default Admin Credentials

- **Username**: `admin`
- **Password**: `admin123`

⚠️ **Important**: Change the admin password after first login in production!

## Usage Guide

### For Administrators

1. **Login** with admin credentials
2. Navigate to the **Admin Dashboard**
3. Click **Create New Election**
4. Fill in election details:
   - Title and description
   - Start and end dates
   - Add candidates (minimum 2)
5. Elections are automatically active once created

### For Voters

1. **Register** a new account or **Login** if you already have one
2. Browse **Active Elections** on the home page
3. Click on an election to view details and candidates
4. Select your preferred candidate and **Submit Vote**
5. View **Results** to see vote counts (updates in real-time)

## Blockchain Features

- **Proof of Work**: Blocks are mined using a difficulty-based algorithm
- **Immutability**: Once a vote is recorded, it cannot be altered
- **Transparency**: All votes are publicly viewable via API endpoints
- **Verification**: Blockchain integrity can be verified at any time

## API Endpoints

- `GET /api/blockchain` - View the entire blockchain
- `GET /api/stats` - Get blockchain statistics

## Project Structure

```
votingapp/
├── app.py                 # Flask application and routes
├── blockchain.py          # Blockchain implementation
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── templates/            # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── election_detail.html
│   ├── results.html
│   ├── admin.html
│   └── create_election.html
└── voting_system.db      # SQLite database (created on first run)
```

## Production Deployment

### Environment Variables

Create a `.env` file (or set environment variables) with the following:

```bash
# Flask Configuration
FLASK_ENV=production
FLASK_DEBUG=False
FLASK_HOST=0.0.0.0
FLASK_PORT=5000

# Security (IMPORTANT: Change these!)
SECRET_KEY=your-super-secret-key-change-this-min-32-characters

# Database
DATABASE_URL=sqlite:///voting_system.db
# For PostgreSQL: DATABASE_URL=postgresql://user:password@localhost/voting_system

# Session Security (set to True if using HTTPS)
SESSION_COOKIE_SECURE=False
```

### Production Checklist

1. ✅ **Security**
   - Set a strong `SECRET_KEY` (minimum 32 characters)
   - Set `SESSION_COOKIE_SECURE=True` if using HTTPS
   - Use environment variables instead of hardcoded values
   - Change default admin password
   - Enable HTTPS with valid SSL certificate

2. ✅ **Database**
   - Use PostgreSQL or MySQL for production (update `DATABASE_URL`)
   - Set up regular database backups
   - Configure connection pooling

3. ✅ **Server Setup**
   - Use a production WSGI server (Gunicorn, uWSGI)
   - Set up process manager (systemd, supervisor)
   - Configure reverse proxy (Nginx, Apache)
   - Enable firewall and security rules

4. ✅ **SMTP Configuration**
   - Configure SMTP settings via Admin Panel
   - Test email delivery before going live
   - Use secure email credentials (App Passwords for Gmail)

5. ✅ **Monitoring & Logging**
   - Set up application logging
   - Monitor server resources
   - Configure error tracking
   - Set up uptime monitoring

### Deployment Options

#### Option 1: Using Gunicorn (Recommended)

1. Install Gunicorn:
   ```bash
   pip install gunicorn
   ```

2. Run with Gunicorn:
   ```bash
   gunicorn -w 4 -b 0.0.0.0:5000 app:app
   ```

3. For production, create a `gunicorn_config.py`:
   ```python
   bind = "0.0.0.0:5000"
   workers = 4
   worker_class = "sync"
   timeout = 120
   keepalive = 5
   ```

#### Option 2: Using Docker

Create a `Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
```

#### Option 3: Platform as a Service (PaaS)

- **Heroku**: Use `Procfile` with `web: gunicorn app:app`
- **Railway**: Auto-detects Flask apps
- **Render**: Supports Python apps with minimal configuration
- **DigitalOcean App Platform**: Simple deployment with Git

### Nginx Configuration Example

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Systemd Service Example

Create `/etc/systemd/system/votingapp.service`:
```ini
[Unit]
Description=Blockchain Voting App
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/path/to/votingapp
Environment="PATH=/path/to/votingapp/venv/bin"
ExecStart=/path/to/votingapp/venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app

[Install]
WantedBy=multi-user.target
```

Then:
```bash
sudo systemctl daemon-reload
sudo systemctl enable votingapp
sudo systemctl start votingapp
```

## Responsive Design

The application is fully responsive and optimized for:
- 📱 **Mobile devices** (320px and above)
- 📱 **Tablets** (768px and above)
- 💻 **Desktops** (992px and above)
- 🖥️ **Large screens** (1200px and above)

All features work seamlessly across all device sizes without any functionality loss.

## Security Considerations

For production deployment:

1. ✅ Change the `SECRET_KEY` via environment variable
2. ✅ Use a production-grade database (PostgreSQL, MySQL)
3. ✅ Enable HTTPS with valid SSL certificate
4. ⚠️ Consider implementing rate limiting
5. ⚠️ Add additional authentication measures (2FA)
6. ✅ Admin panel access is already secured
7. ✅ Regularly backup the blockchain and database
8. ✅ Set up proper logging and monitoring

## How It Works

1. **User Registration/Login**: Voters create accounts and authenticate
2. **Election Creation**: Admins create elections with candidates
3. **Voting Process**:
   - Voter selects a candidate
   - Vote is added to pending transactions
   - Block is mined and added to blockchain
   - Vote is permanently recorded
4. **Result Verification**: Results are calculated from blockchain data

## Future Enhancements

- [ ] Email verification for voter registration
- [ ] Multi-node blockchain network
- [ ] Vote encryption for privacy
- [ ] Real-time notifications
- [ ] Advanced analytics dashboard
- [ ] Export results to PDF/CSV
- [ ] Blockchain explorer interface

## License

This project is open source and available for educational purposes.

## Support @ronanop

For issues or questions, please create an issue in the repository.

---

**Built by Rishabh Gaur with ❤️ using Flask and Python**

