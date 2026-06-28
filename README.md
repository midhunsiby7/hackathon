# CodeSphere — Virtual Collaborative Classroom & Live Coding Workspace

[![NASA Space Apps 2025](https://img.shields.io/badge/NASA%20Space%20Apps%20Hackathon-2025-blue.svg)](https://www.spaceappschallenge.org/)
[![Amal Jyothi College](https://img.shields.io/badge/Hosted%20At-Amal%20Jyothi%20College%20of%20Engineering-red.svg)](https://www.amaljyothi.ac.in/)
[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Framework-Flask%20%2F%20Flask--SocketIO-green.svg)](https://flask.palletsprojects.com/)
[![Firebase](https://img.shields.io/badge/Auth-Firebase-orange.svg)](https://firebase.google.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An advanced, real-time collaborative coding classroom developed for the **NASA Space Apps Challenge 2025** hackathon conducted at **Amal Jyothi College of Engineering, Kanjirappally**. 

**CodeSphere** bridges the gap between instructors and students in virtual classrooms, providing peer-to-peer audio/video feeds, an synchronized real-time code editor, and interactive multi-language code execution directly inside a high-fidelity web-based terminal.

---

## 🚀 Key Features

*   **Real-time Collaborative Code Editor**: High-performance editor powered by [CodeMirror](https://codemirror.net/). Supports syntax highlighting, line wrapping, and automatic indentation for **Python**, **JavaScript**, **C++**, and **Java**.
*   **WebRTC Peer-to-Peer Audio & Video**: Full-mesh video conferencing using native WebRTC with integrated STUN/TURN servers to bypass NATs/Firewalls.
*   **Synchronized Code & State Updates**: Low-latency communication layer built on **Socket.io** that propagates editor changes, language selection, and cursor state instantly across all participants.
*   **Interactive Terminal & Input Redirection**: Built-in console powered by [xterm.js](https://xtermjs.org/). Code is executed in real-time on the server via background processes (with timeouts) or falls back to **Judge0 CE API**. Supports **standard input redirection (stdin)**, allowing participants to type input directly into the terminal for running programs.
*   **Classroom Permissions & Controls (Teacher/Student Roles)**:
    *   **Teacher (Host)**: Can show/hide the code editor for students, change the active language/boilerplate code, and selectively grant or revoke edit permissions to individual students or the entire room.
    *   **Student (Participant)**: Joins as a viewer and coder. Once edit access is granted by the teacher, they can type, modify, and execute scripts in the shared editor.
*   **Secure Authentication**: Firebase Auth integrations featuring **Google Sign-In** and email/password registration.
*   **Persistent User Profiling**: Stores user identities, roles, and profiles inside a MySQL relational database.

---

## 🛠️ Tech Stack

*   **Frontend**: 
    *   HTML5 / CSS3 (Responsive glassmorphic UI)
    *   JavaScript (ES6 Modules)
    *   [CodeMirror 5](https://codemirror.net/5/) (Collaborative Editor)
    *   [xterm.js](https://xtermjs.org/) (Interactive Web Terminal)
    *   [Socket.io-client](https://socket.io/) (Real-time events)
    *   WebRTC (Audio & Video tracks exchange)
*   **Backend**: 
    *   [Flask](https://flask.palletsprojects.com/) (Python Web Server)
    *   [Flask-SocketIO](https://flask-socketio.readthedocs.io/) (WebSocket Engine)
    *   [Firebase Admin SDK](https://firebase.google.com/docs/admin/setup) (Authentication Token Verification)
*   **Database**: 
    *   MySQL (User roles and database state management)
*   **APIs & Third-Party**:
    *   [Judge0 CE](https://judge0.com/) (RapidAPI Compilation Host for fallbacks)
    *   Firebase Web SDK (Client authentication flow)

---

## 📂 Project Structure

```text
├── app.py                      # Main Flask Backend (Socket.io event loops, code runner)
├── requirements.txt            # Python environment dependencies
├── myserviceAccountKey.json    # Firebase admin service credentials (git-ignored)
├── .env                        # System environment variables (git-ignored)
├── .gitignore                  # Git untracked pattern definitions
├── static/
│   ├── css/
│   │   └── style.css           # Global layout, editor and video call stylesheets
│   └── js/
│       ├── socket.js           # Socket.io connection setup and configuration
│       ├── video.js            # WebRTC signaling, peer discovery, and stream management
│       ├── editor.js           # CodeMirror synchronization, execution handlers, xterm.js setup
│       └── ui.js               # Teacher actions, room URL copying, and layout toggling
└── templates/
    ├── login.html              # Firebase authentication landing page
    ├── home.html               # Main dashboard to create/join meetings
    └── meeting.html            # Virtual classroom collaborative interface
```

---

## ⚙️ Installation & Setup

Follow these steps to deploy and run **CodeSphere** locally:

### 1. Prerequisites
Make sure you have the following installed on your machine:
*   [Python 3.8+](https://www.python.org/downloads/)
*   [MySQL Server](https://dev.mysql.com/downloads/installer/)
*   Node.js (optional, if you plan to compile front-end assets or run local Node scripts)
*   A C++ Compiler (`g++`) if you plan to run local C++ programs in the interactive terminal.

### 2. Clone the Repository
```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

### 3. Set Up Virtual Environment & Dependencies
Create a Python virtual environment to isolate the packages:
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```
Install the package dependencies:
```bash
pip install -r requirements.txt
```

### 4. Create the Database Schema
Log in to your local MySQL client and run the following command to initialize the database:
```sql
CREATE DATABASE codesphere;

USE codesphere;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255),
    role VARCHAR(50) DEFAULT 'student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 5. Setup Firebase Authentication
1. Go to the [Firebase Console](https://console.firebase.google.com/).
2. Create a new Firebase project (e.g., `codesphere`).
3. Enable **Email/Password** and **Google** under **Build > Authentication > Sign-in method**.
4. Go to **Project Settings > Service accounts**, click **Generate new private key**, download the JSON file, rename it to `myserviceAccountKey.json`, and place it in the root of the project directory.
5. Go to **Project Settings > General**, register a Web App, and copy the config details (API Key, Project ID, Auth Domain) to put into the `.env` file.

### 6. Create Environment Configuration
Create a `.env` file in the root directory and fill in your configurations:
```env
# Application Secret Key
SECRET_KEY=your_secret_key_here

# Firebase Web App Config (for client frontend)
FIREBASE_API_KEY=your_firebase_api_key
FIREBASE_AUTH_DOMAIN=your_firebase_auth_domain
FIREBASE_PROJECT_ID=your_firebase_project_id

# MySQL Connection Details
DB_HOST=127.0.0.1
DB_USER=your_db_username
DB_PASSWORD=your_db_password
DB_NAME=codesphere
DB_PORT=3306

# Code Compiler API Key (Judge0 - RapidAPI)
RAPIDAPI_KEY=your_rapidapi_key_for_judge0
```

### 7. Run the Application
Start the Flask-SocketIO development server:
```bash
python app.py
```
The server will start on **`http://localhost:5055`**. Open this address in your browser to log in and start using CodeSphere.

---

## 💻 How It Works (Protocol Details)

### WebRTC Connection Flow
```mermaid
sequenceDiagram
    participant User A (Joiner)
    participant Server (Socket.io)
    participant User B (Existing)

    User A->>Server: join { room_id }
    Server-->>User A: existing_participants { sids }
    Note over User A: Create PeerConnection for B
    User A->>Server: signal { target_sid: B, sdp: Offer }
    Server->>User B: signal { sender_sid: A, sdp: Offer }
    Note over User B: Create PeerConnection for A
    User B->>Server: signal { target_sid: A, sdp: Answer }
    Server->>User A: signal { sender_sid: B, sdp: Answer }
    Note over User A, User B: P2P Audio/Video Streams Established
```

### Collaborative Editor Sync
*   **Code Syncing**: Key inputs are captured in CodeMirror. The frontend emits a `code_changed` socket event containing the character payload. The backend broadcasts `code_update` to all other participants in the room, keeping the editors completely in sync.
*   **State Permissions**: By default, classroom sessions are teacher-led. Students are only granted keyboard control once the teacher selects them in the dashboard and clicks **Grant**, which emits a custom `permission_update` command.

---

## 👥 Meet the Team

*   **Member Name** - *Role / Focus* — [GitHub Profile](https://github.com/)
*   **Member Name** - *Role / Focus* — [GitHub Profile](https://github.com/)
*   **Member Name** - *Role / Focus* — [GitHub Profile](https://github.com/)
*   **Member Name** - *Role / Focus* — [GitHub Profile](https://github.com/)

*(Feel free to update this section with your team's details!)*

---

## 🎖️ Acknowledgements

*   **NASA Space Apps Challenge 2025** for organizing the global hackathon.
*   **Amal Jyothi College of Engineering, Kanjirappally** for hosting the event and providing the guidance/facilities.
