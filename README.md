# ✈️ TravelGo — Cloud-Based Travel Booking System (AWS)

## 🚀 Overview

TravelGo is a full-stack travel booking web application deployed on AWS.
It allows users to book buses, trains, flights, and hotels with real-time cloud integration using DynamoDB and SNS.

---

## 🧰 Tech Stack

### 🔹 Frontend

* HTML, CSS (Jinja Templates)

### 🔹 Backend

* Python Flask

### 🔹 Cloud (AWS)

* **EC2 (t3.micro)** → Hosting Flask app
* **DynamoDB** → NoSQL database for users & bookings
* **SNS (Simple Notification Service)** → Email notifications

### 🔹 Libraries

* boto3 (AWS SDK)
* werkzeug (password hashing)

---

## ☁️ System Architecture

User → Flask App (EC2) → DynamoDB → SNS → Email Notification

---

## ✨ Features

* User Registration & Login (secure password hashing)
* Travel Booking System:

  * Bus
  * Train
  * Flight
  * Hotel
* Seat/Room Selection
* Payment Simulation
* Booking Dashboard
* Cancel Booking
* Real-time Email Notification (SNS)

---

## 🔥 Project Evolution

| Version | Description                   |
| ------- | ----------------------------- |
| v1      | Flask + SQLite (local app)    |
| v2      | Migrated to AWS DynamoDB      |
| v3      | Added SNS email notifications |
| v4      | Deployed on AWS EC2           |

---

## ⚙️ Complete Setup Guide (Step-by-Step)

### 1️⃣ Launch EC2 Instance

* Instance Type: `t3.micro`
* OS: Ubuntu
* Allow ports:

  * SSH (22)
  * Custom TCP (5000)

---

### 2️⃣ Connect to EC2

```bash
ssh ubuntu@<your-ec2-public-ip>
```

---

### 3️⃣ Clone Repository

```bash
git clone https://github.com/your-username/TravelGo.git
cd TravelGo
```

---

### 4️⃣ Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

---

### 5️⃣ Install Dependencies

```bash
pip install flask boto3 werkzeug
```

---

### 6️⃣ Configure AWS Resources

#### 🔹 DynamoDB Tables

**Table 1: Travel_user**

* Partition Key: `email` (String)

**Table 2: bookings**

* Partition Key: `booking_id` (String)

**Global Secondary Index (GSI):**

* Name: `email-index`
* Key: `email`

---

#### 🔹 SNS Topic

* Create SNS Topic
* Subscribe using Email
* Confirm subscription

---

### 7️⃣ Set Environment Variables

```bash
export AWS_REGION="us-east-1"
export SNS_TOPIC_ARN="your-sns-topic-arn"
export FLASK_SECRET_KEY="your-secret-key"
```

---

### 8️⃣ Run Application

```bash
python app.py
```

---

### 9️⃣ Access Application

```text
http://<your-ec2-public-ip>:5000
```

---

## 📸 Output

* Booking stored in DynamoDB
* Email notification sent via SNS
* Live web app hosted on EC2

---

## 🧠 Challenges Faced & Fixes

* Region mismatch (AWS resources not visible)
* DynamoDB table name case-sensitivity
* Missing IAM roles for EC2
* Security group port issues
* Virtual environment reset after session refresh

---

## 🎯 Key Learnings

* AWS service integration (EC2, DynamoDB, SNS)
* Cloud deployment & debugging
* Backend system design
* Handling real-world errors in production-like environment

---
