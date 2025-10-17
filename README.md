# Smart Parking System

A web-based smart parking management system built with Flask and SQLite.

## Features
- User and admin authentication
- Book, park, and release parking spots
- Real-time calculation of parking cost (in INR)
- Admin dashboard with revenue and occupancy summaries
- User dashboard with booking history
- Responsive UI with modals for actions

## Setup Instructions

### 1. Clone the repository
```
git clone <repo-url>
cd dumbb
```

### 2. Create a virtual environment (optional but recommended)
```
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate
```

### 3. Install dependencies
```
pip install -r requirements.txt
```

### 4. Run the application
```
python app.py
```
The app will be available at [http://localhost:5000](http://localhost:5000)

## Default Admin Login
- **Email:** admin@app.com
- **Password:** password

## Project Structure
```
├── app.py                # Main Flask app
├── models.py             # Database models (if used separately)
├── requirements.txt      # Python dependencies
├── smart_parking.db      # SQLite database (auto-created)
├── static/
│   └── style.css         # CSS styles
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── inspect_lot.html
│   └── login.html
└── venv/                 # (optional) Python virtual environment
```

## Usage
- Register as a user or log in as admin
- Book a parking spot, park your vehicle, and release when done
- Admins can add/edit/delete lots and view summaries

## Notes
- This is a demo/development server. Do not use in production as-is.
- Passwords are stored in plain text for demo purposes—**do not use real credentials**.

