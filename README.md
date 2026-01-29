# Django News Application

A comprehensive news platform built with Django featuring role-based access control, article management, subscriptions, automated notifications, and a RESTful API.

---

## Features

### User Roles & Permissions
- **Readers**: View articles, subscribe to publishers and journalists
- **Journalists**: Create, edit, and submit articles for approval
- **Editors**: Review and approve articles for publication

### Core Functionality
- Custom user authentication with role-based access control  
- Article creation and approval workflow  
- Publisher and journalist profiles  
- Subscription system (publishers or individual journalists)  
- Automated email notifications when articles are approved  
- Automatic posting to X (Twitter) when articles are published  
- RESTful API with subscription-based filtering  
- Comprehensive unit tests for API endpoints  

---

## Technology Stack

- **Backend**: Django 4.2+
- **Database**: MariaDB
- **API**: Django REST Framework
- **Email**: Django Email System
- **External APIs**: X (Twitter) API v2

---

## Installation & Setup

### Prerequisites
- Python 3.8+
- MariaDB 10.5+
- pip

---

### Clone the Project

```bash
git clone <repository-url>
cd news_project
```

---

### Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate
```

---

### Install Dependencies

```bash
pip install -r requirements.txt
```

---

### Database Setup

```sql
CREATE DATABASE news_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

---

### Environment Variables

```bash
cp .env.example .env
```

Configure:
- Database credentials
- Email SMTP credentials
- Twitter (X) API keys (optional)

---

### Run Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

---

### Create Superuser

```bash
python manage.py createsuperuser
```

---

### Run Server

```bash
python manage.py runserver
```

Open: http://127.0.0.1:8000/

---

## API Endpoints

- `GET /api/articles/`
- `GET /api/articles/by_publisher/?publisher_id=X`
- `GET /api/articles/by_journalist/?journalist_id=X`
- `GET /api/articles/subscriptions/`
- `GET /api/publishers/`
- `GET /api/journalists/`

Authentication:
- Session Authentication
- Basic Authentication

Example:

```bash
curl -u username:password http://127.0.0.1:8000/api/articles/
```

---

## Running Tests

```bash
python manage.py test news
```

---

## Project Structure

```
news_project/
├── news/
├── templates/
├── manage.py
├── requirements.txt
└── README.md
```

---

## Security

- Role-based access control
- Django permissions
- CSRF protection
- Secure sessions

---

## License

Educational use – Django Capstone Project.