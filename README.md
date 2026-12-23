# CRAVORA – Online Food Delivery Platform

**A full-stack food delivery web application built using Python Flask, HTML, CSS, JavaScript and SQLite, with planned AWS integration.**

CRAVORA is an online food delivery platform that connects customers with restaurants through a simple and user-friendly interface. Customers can explore restaurants, view food menus, place orders and track delivery information. Restaurant partners can manage their food menus and customer orders, while administrators can monitor platform activities.

## Features

### Customer Module
- Customer registration and login.
- Browse available restaurants.
- View restaurant details and food menus.
- Add food items to the cart.
- Place food orders.
- View previous orders.
- Track order and delivery information.
- Submit restaurant reviews and ratings.

### Restaurant Partner Module
- Restaurant registration and login.
- Restaurant dashboard.
- Add new food items.
- Update food details and prices.
- Delete food items.
- Manage food availability.
- View customer orders.
- Update order status.
- Manage delivery partner information.
- Update delivery location.

### Admin Module
- Secure administrator login.
- Admin dashboard with platform statistics.
- View registered customers.
- View registered restaurants.
- Monitor customer orders.
- Manage and view food items.
- View restaurant reviews.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| HTML5 | Web page structure |
| CSS3 | Styling and responsive design |
| JavaScript | Frontend interactions |
| SQLite | Database management |
| Git & GitHub | Version control and project hosting |

## Project Structure

```text
CRAVORA/
│
├── app.py
├── requirements.txt
├── README.md
├── seed_data.py
├── set_food_images.py
├── update_food_images.py
│
├── backend/
│   ├── auth.py
│   ├── database.py
│   ├── notifications.py
│   ├── orders.py
│   └── restaurants.py
│
├── templates/
│   ├── index.html
│   ├── customer/
│   │   ├── cart.html
│   │   ├── checkout.html
│   │   ├── login.html
│   │   ├── orders.html
│   │   ├── register.html
│   │   └── restaurant_details.html
│   │
│   ├── restaurant/
│   │   ├── dashboard.html
│   │   ├── login.html
│   │   ├── orders.html
│   │   └── register.html
│   │
│   └── admin/
│       ├── customers.html
│       ├── dashboard.html
│       ├── foods.html
│       ├── login.html
│       ├── orders.html
│       └── reviews.html
│
└── static/
    ├── css/
    │   └── style.css
    ├── js/
    │   └── main.js
    └── images/
        ├── foods/
        └── restaurants/
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Dollyharshini/CRAVORA.git
cd CRAVORA
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Virtual Environment

For Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install Required Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables

Configure the following environment variables before using the administrator login:

- `CRAVORA_SECRET_KEY`
- `CRAVORA_ADMIN_USERNAME`
- `CRAVORA_ADMIN_PASSWORD`

Keep passwords and secret keys private. Do not upload them to GitHub.

### 6. Run the Application

```bash
python app.py
```

Open the following address in your browser:

`http://127.0.0.1:5000/`

## AWS Integration – Project Scope

The project is designed around the following AWS services for future cloud deployment and integration:

| AWS Service | Intended Purpose |
|---|---|
| Amazon EC2 | Hosting the Flask application |
| Amazon DynamoDB | Cloud database storage |
| AWS IAM | Access and permission management |
| Amazon SNS | Order and notification services |

**Note:** The current uploaded application uses SQLite. AWS service integration and cloud deployment are planned enhancements and are not claimed as completed.

## Security

- Password hashing through the authentication module.
- Session-based user authentication.
- Role-based access for customer, restaurant and admin pages.
- Environment-based secret key and administrator credentials.
- Server-side validation of checkout information.
- Customer order ownership verification.

## Future Enhancements

- Complete AWS cloud integration.
- Online payment gateway.
- Enhanced real-time delivery tracking.
- Automated order notifications.
- Cloud-based database management.
- Live website deployment.

---

**Developed as a B.Tech Computer Science and Engineering project.**

**Project Name: CRAVORA**