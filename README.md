# BookHub

An online bookstore web application developed
as a Software Engineering course project.

## Project Overview

BookHub allows users to browse books, create
accounts, log in, add books to their shopping
cart, and generate a receipt after completing
a purchase.

## Core Features

- User Registration
- Secure User Login
- Book Homepage
- Add to Cart
- Shopping Cart Management
- Bill Calculation
- Receipt Generation

## Technologies Used

- Python
- Flask
- HTML
- CSS
- SQLite
- Git and GitHub

## Project Structure

```plaintext
BookHub/
│
├── MS_Project/
│   └── Project_Plan.csv
│
├── Jira/
│   └── User_Stories.csv
│
├── Website/
│   ├── app.py
│   ├── requirements.txt
│   ├── templates/
│   │   ├── base.html
│   │   ├── home.html
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── cart.html
│   │   └── receipt.html
│   │
│   └── static/
│       ├── style.css
│       └── images/
│
├── Documentation/
│   ├── Project_Report.md
│   └── Screenshots/
│
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Mohamed-Al-Saudi/BookHub/
```

### 2. Open the Website Folder

```bash
cd BookHub/Website
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Creates data/books.json
```bash
python seed_books.py 
```

use this if a category ends up under 100
```bash
python seed_books.py --fill-estimated
```

### 5. Run the Application

```bash
python app.py
```

### 6. Open the Website

Open your browser and visit:

http://127.0.0.1:5000

## Database

The application uses SQLite for database
management.

The database is initialized automatically
when the application starts.

## Project Deliverables

- MS Project Plan
- Jira User Stories
- Web Application
- Project Documentation
- Application Screenshots

## Documentation

The complete project documentation is
available in:

[Project Report](Documentation/Project_Report.md)

## Course

Software Engineering

## Team Members

- Mohamed Al-Saudi
- Saif Hossam
- Zaid Wael
- Islam Soliman
- Mohamed Khairy
- Yousef Mohamed

## License

Developed for educational purposes.
