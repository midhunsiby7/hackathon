from flask import Flask, render_template, jsonify, request, session, redirect, url_for, g
from flask_socketio import SocketIO, join_room, leave_room, emit
from flask_cors import CORS
from flask_session import Session
import mysql.connector
import firebase_admin
from firebase_admin import credentials, auth
import os
import logging as logger
from dotenv import load_dotenv
from functools import wraps
import uuid
import requests
import time
import subprocess
import threading
import tempfile
import re
import shutil

# --- App Initialization ---
load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = 'codesphere-secret'
socketio = SocketIO(app, cors_allowed_origins="*")
CORS(app)
app.secret_key = os.getenv("SECRET_KEY", "your_secret_key_here")
app.config["SESSION_TYPE"] = "filesystem"
Session(app)
cred = credentials.Certificate("myserviceAccountKey.json")
firebase_admin.initialize_app(cred)

# In-memory stores for session data
rooms = {} 
room_hosts = {}
running_processes = {}  # Store running code execution processes

# --- Database Setup ---
DB_CONFIG = { 'host': os.getenv("DB_HOST"), 'user': os.getenv("DB_USER"), 'password': os.getenv("DB_PASSWORD"), 'database': os.getenv("DB_NAME"), 'port': int(os.getenv("DB_PORT", 3306)), 'ssl_disabled': True, 'autocommit': False }
def get_db_connection():
    if 'db_conn' not in g:
        g.db_conn = mysql.connector.connect(**DB_CONFIG)
        g.cursor = g.db_conn.cursor(dictionary=True, buffered=True)
    return g.db_conn, g.cursor
@app.teardown_appcontext
def close_db_connection(exception):
    db_conn = g.pop('db_conn', None)
    if db_conn is not None: db_conn.close()

# --- Auth Decorator & User Routes ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"): return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return wrapper

@app.route("/")
def login_page(): return render_template("login.html")

@app.route("/firebase-config")
def firebase_config():
    return jsonify({ "apiKey": os.getenv("FIREBASE_API_KEY"), "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN"), "projectId": os.getenv("FIREBASE_PROJECT_ID") })

@app.route("/firebase-login", methods=["POST"])
def firebase_login():
    try:
        id_token = request.json.get("idToken")
        decoded_token = auth.verify_id_token(id_token, clock_skew_seconds=10)
        email = decoded_token.get('email')
        if not email: return jsonify({"error": "Email not found"}), 400
        conn, cursor = get_db_connection()
        cursor.execute("SELECT * FROM users WHERE email = %s LIMIT 1", (email,))
        user = cursor.fetchone()
        if not user:
            cursor.execute("INSERT INTO users (email, name, role) VALUES (%s,%s,%s)", (email, email.split('@')[0], 'student'))
            conn.commit()
            cursor.execute("SELECT * FROM users WHERE email = %s LIMIT 1", (email,))
            user = cursor.fetchone()
        session["user_id"], session["user_email"], session["user_name"], session["role"] = user["id"], user["email"], user["name"], user.get("role", "student")
        return jsonify({"ok": True})
    except Exception as e:
        logger.error(f"Login failed: {e}")
        return jsonify({"error": str(e)}), 400

@app.route('/home')
@login_required
def home():
    conn, cursor = get_db_connection()
    cursor.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
    user = cursor.fetchone()
    if not user:
        session.clear()
        return redirect(url_for('login_page'))
    return render_template('home.html', user=user)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

@app.route('/meeting/create')
@login_required
def create_meeting():
    return redirect(url_for('meeting', room_id=str(uuid.uuid4())))

@app.route("/meeting/<room_id>")
@login_required
def meeting(room_id):
    user_id = session.get("user_id")
    current_user_role = 'student'
    if room_id not in room_hosts:
        room_hosts[room_id] = user_id
        current_user_role = 'teacher'
    elif room_hosts[room_id] == user_id:
        current_user_role = 'teacher'
    user_data = {"id": user_id, "name": session.get("user_name"), "db_role": session.get("role")}
    return render_template("meeting.html", room_id=room_id, user=user_data, user_role=current_user_role)

@app.route('/run-code', methods=['POST'])
@login_required
def run_code():
    data = request.get_json()
    code_to_run, language_id, stdin_input = data.get('code', ''), data.get('language_id'), data.get('stdin', '')
    if not language_id: return jsonify({'error': 'Language not specified'}), 400
    api_url = "https://judge0-ce.p.rapidapi.com/submissions"
    headers = { "content-type": "application/json", "X-RapidAPI-Key": os.getenv("RAPIDAPI_KEY"), "X-RapidAPI-Host": "judge0-ce.p.rapidapi.com" }
    payload = { "language_id": language_id, "source_code": code_to_run, "stdin": stdin_input }
    try:
        response = requests.post(api_url, json=payload, headers=headers, params={"base64_encoded": "false", "wait": "true"})
        response.raise_for_status()
        result = response.json()
        output = result.get('stderr') or result.get('compile_output') or result.get('stdout') or "Code executed with no output."
        return jsonify({'output': output})
    except requests.exceptions.RequestException as e:
        return jsonify({'error': f'API Error: {str(e)}'}), 500

# --- Socket.IO Events ---
def update_and_broadcast_participants(room_id):
    if room_id in rooms:
        socketio.emit('participant_list_updated', {'participants': rooms[room_id]}, to=room_id)

@socketio.on('join')
def on_join(data):
    room_id, user_name = data['room_id'], session.get("user_name", "Anonymous")
    join_room(room_id)
    if room_id not in rooms: rooms[room_id] = []
    rooms[room_id].append({'sid': request.sid, 'name': user_name})
    other_users_sids = [p['sid'] for p in rooms[room_id] if p['sid'] != request.sid]
    socketio.emit('existing_participants', {'sids': other_users_sids}, to=request.sid)
    update_and_broadcast_participants(room_id)

@socketio.on('disconnect')
def on_disconnect():
    # Clean up running processes
    for room_id, process_info in list(running_processes.items()):
        if process_info.get('sid') == request.sid:
            try:
                process_info['process'].terminate()
            except:
                pass
            del running_processes[room_id]
    
    for room, participants in list(rooms.items()):
        participant_to_remove = next((p for p in participants if p['sid'] == request.sid), None)
        if participant_to_remove:
            participants.remove(participant_to_remove)
            if not participants:
                del rooms[room]
                if room in room_hosts: del room_hosts[room]
            else:
                update_and_broadcast_participants(room)
            socketio.emit('user_left', {'sid': request.sid}, to=room)
            break

@socketio.on('signal')
def on_signal(data):
    signal_data = data['signal_data']
    signal_data['sender_sid'] = request.sid
    socketio.emit('signal', signal_data, to=data['target_sid'])

@socketio.on('code_changed')
def on_code_changed(data):
    socketio.emit('code_update', {'code': data['code']}, to=data['room_id'], skip_sid=request.sid)

@socketio.on('language_changed')
def on_language_changed(data):
    if data.get('room_id'):
        socketio.emit('language_update', {'language_id': data.get('language_id'), 'mode': data.get('mode')}, to=data.get('room_id'))

@socketio.on('toggle_editor_visibility')
def on_toggle_editor(data):
    socketio.emit('editor_state_changed', {'visible': data.get('is_visible')}, to=data.get('room_id'))

@socketio.on('grant_edit_access')
def on_grant_edit_access(data):
    if data.get('target_sid'):
        socketio.emit('permission_update', {'can_edit': True}, to=data.get('target_sid'))

@socketio.on('grant_access_to_all')
def on_grant_access_to_all(data):
    if data.get('room_id'):
        socketio.emit('permission_update', {'can_edit': True}, to=data.get('room_id'), skip_sid=request.sid)

@socketio.on('revoke_all_access')
def on_revoke_all_access(data):
    if data.get('room_id'):
        socketio.emit('permission_update', {'can_edit': False}, to=data.get('room_id'), skip_sid=request.sid)

# ============== CODE EXECUTION HANDLERS ==============

@socketio.on('start_run')
def handle_code_execution(data):
    """Handle code execution request"""
    try:
        code = data.get('code', '')
        language_id = data.get('language_id', '71')
        room_id = data.get('room_id')
        
        print(f"\n{'='*50}")
        print(f"[CODE EXECUTION] Room: {room_id}, Language: {language_id}, Code length: {len(code)}")
        print(f"{'='*50}\n")
        
        if not code.strip():
            socketio.emit('code_execution_error', {'message': 'No code provided'}, room=room_id)
            return
        
        if room_id in running_processes:
            socketio.emit('code_execution_error', {'message': 'A program is already running'}, room=room_id)
            return
        
        # Emit run started - NO broadcast parameter
        socketio.emit('run_started', {}, room=room_id)
        
        # Execute code based on language
        if language_id == '71':
            execute_python(code, room_id)
        elif language_id == '63':
            execute_nodejs(code, room_id)
        elif language_id == '54':
            execute_cpp(code, room_id)
        elif language_id == '62':
            execute_java(code, room_id)
        else:
            socketio.emit('code_execution_error', {'message': f'Unsupported language ID: {language_id}'}, room=room_id)
            socketio.emit('run_end', {'code': 1}, room=room_id)
            
    except Exception as e:
        print(f"[ERROR] Code execution failed: {str(e)}")
        socketio.emit('code_execution_error', {'message': str(e)}, room=room_id)
        socketio.emit('run_end', {'code': 1}, room=room_id)

def execute_python(code, room_id):
    """Execute Python code"""
    try:
        print(f"[PYTHON] Creating temp file...")
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_file = f.name
        
        print(f"[PYTHON] Starting subprocess...")
        # Use 'python' on Windows, 'python3' on Unix/Linux/Mac
        python_cmd = 'python' if os.name == 'nt' else 'python3'
        process = subprocess.Popen(
            [python_cmd, temp_file],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        running_processes[room_id] = {'process': process, 'sid': request.sid}
        print(f"[PYTHON] Process started with PID: {process.pid}")
        
        def read_output():
            try:
                # Read stdout line by line
                while True:
                    line = process.stdout.readline()
                    if not line:
                        break
                    print(f"[PYTHON OUTPUT] {line.strip()}")
                    socketio.emit('run_output', {'text': line}, room=room_id)
                
                # Wait for process to complete
                return_code = process.wait(timeout=30)
                print(f"[PYTHON] Process completed with code: {return_code}")
                
                # Read stderr
                stderr = process.stderr.read()
                if stderr:
                    print(f"[PYTHON STDERR] {stderr}")
                    socketio.emit('run_error', {'text': stderr}, room=room_id)
                
                socketio.emit('run_end', {'code': return_code}, room=room_id)
                
            except subprocess.TimeoutExpired:
                print(f"[PYTHON] Execution timeout!")
                process.kill()
                socketio.emit('run_error', {'text': 'Execution timeout (30s limit)'}, room=room_id)
                socketio.emit('run_end', {'code': -1}, room=room_id)
            except Exception as e:
                print(f"[PYTHON ERROR] {e}")
                socketio.emit('run_error', {'text': str(e)}, room=room_id)
                socketio.emit('run_end', {'code': 1}, room=room_id)
            finally:
                if room_id in running_processes:
                    del running_processes[room_id]
                try:
                    os.unlink(temp_file)
                except:
                    pass
        
        thread = threading.Thread(target=read_output)
        thread.daemon = True
        thread.start()
        
    except Exception as e:
        print(f"[PYTHON ERROR] {e}")
        socketio.emit('code_execution_error', {'message': str(e)}, room=room_id)
        socketio.emit('run_end', {'code': 1}, room=room_id)

def execute_nodejs(code, room_id):
    """Execute Node.js code"""
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False) as f:
            f.write(code)
            temp_file = f.name
        
        process = subprocess.Popen(
            ['node', temp_file],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        running_processes[room_id] = {'process': process, 'sid': request.sid}
        
        def read_output():
            try:
                while True:
                    line = process.stdout.readline()
                    if not line:
                        break
                    socketio.emit('run_output', {'text': line}, room=room_id)
                
                return_code = process.wait(timeout=30)
                stderr = process.stderr.read()
                if stderr:
                    socketio.emit('run_error', {'text': stderr}, room=room_id)
                
                socketio.emit('run_end', {'code': return_code}, room=room_id)
            except subprocess.TimeoutExpired:
                process.kill()
                socketio.emit('run_error', {'text': 'Execution timeout'}, room=room_id)
                socketio.emit('run_end', {'code': -1}, room=room_id)
            finally:
                if room_id in running_processes:
                    del running_processes[room_id]
                try:
                    os.unlink(temp_file)
                except:
                    pass
        
        thread = threading.Thread(target=read_output)
        thread.daemon = True
        thread.start()
        
    except Exception as e:
        socketio.emit('code_execution_error', {'message': str(e)}, room=room_id)
        socketio.emit('run_end', {'code': 1}, room=room_id)

def execute_cpp(code, room_id):
    """Execute C++ code"""
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.cpp', delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Executable extension based on OS
        exe_extension = '.exe' if os.name == 'nt' else '.out'
        exe_file = source_file.replace('.cpp', exe_extension)
        
        # Compile
        compile_process = subprocess.run(
            ['g++', source_file, '-o', exe_file],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if compile_process.returncode != 0:
            socketio.emit('run_error', {'text': f"Compilation Error:\n{compile_process.stderr}"}, room=room_id)
            socketio.emit('run_end', {'code': 1}, room=room_id)
            os.unlink(source_file)
            return
        
        # Run executable
        process = subprocess.Popen(
            [exe_file],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        running_processes[room_id] = {'process': process, 'sid': request.sid}
        
        def read_output():
            try:
                while True:
                    line = process.stdout.readline()
                    if not line:
                        break
                    socketio.emit('run_output', {'text': line}, room=room_id)
                
                return_code = process.wait(timeout=30)
                stderr = process.stderr.read()
                if stderr:
                    socketio.emit('run_error', {'text': stderr}, room=room_id)
                
                socketio.emit('run_end', {'code': return_code}, room=room_id)
            except subprocess.TimeoutExpired:
                process.kill()
                socketio.emit('run_error', {'text': 'Execution timeout'}, room=room_id)
                socketio.emit('run_end', {'code': -1}, room=room_id)
            finally:
                if room_id in running_processes:
                    del running_processes[room_id]
                try:
                    os.unlink(source_file)
                    os.unlink(exe_file)
                except:
                    pass
        
        thread = threading.Thread(target=read_output)
        thread.daemon = True
        thread.start()
        
    except Exception as e:
        socketio.emit('code_execution_error', {'message': str(e)}, room=room_id)
        socketio.emit('run_end', {'code': 1}, room=room_id)

def execute_java(code, room_id):
    """Execute Java code"""
    try:
        # Extract class name
        class_match = re.search(r'public\s+class\s+(\w+)', code)
        if not class_match:
            socketio.emit('run_error', {'text': 'No public class found in Java code'}, room=room_id)
            socketio.emit('run_end', {'code': 1}, room=room_id)
            return
        
        class_name = class_match.group(1)
        temp_dir = tempfile.mkdtemp()
        java_file = os.path.join(temp_dir, f'{class_name}.java')
        
        with open(java_file, 'w') as f:
            f.write(code)
        
        # Compile
        compile_process = subprocess.run(
            ['javac', java_file],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if compile_process.returncode != 0:
            socketio.emit('run_error', {'text': f"Compilation Error:\n{compile_process.stderr}"}, room=room_id)
            socketio.emit('run_end', {'code': 1}, room=room_id)
            shutil.rmtree(temp_dir)
            return
        
        # Run
        process = subprocess.Popen(
            ['java', '-cp', temp_dir, class_name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        running_processes[room_id] = {'process': process, 'sid': request.sid}
        
        def read_output():
            try:
                while True:
                    line = process.stdout.readline()
                    if not line:
                        break
                    socketio.emit('run_output', {'text': line}, room=room_id)
                
                return_code = process.wait(timeout=30)
                stderr = process.stderr.read()
                if stderr:
                    socketio.emit('run_error', {'text': stderr}, room=room_id)
                
                socketio.emit('run_end', {'code': return_code}, room=room_id)
            except subprocess.TimeoutExpired:
                process.kill()
                socketio.emit('run_error', {'text': 'Execution timeout'}, room=room_id)
                socketio.emit('run_end', {'code': -1}, room=room_id)
            finally:
                if room_id in running_processes:
                    del running_processes[room_id]
                try:
                    shutil.rmtree(temp_dir)
                except:
                    pass
        
        thread = threading.Thread(target=read_output)
        thread.daemon = True
        thread.start()
        
    except Exception as e:
        socketio.emit('code_execution_error', {'message': str(e)}, room=room_id)
        socketio.emit('run_end', {'code': 1}, room=room_id)

@socketio.on('send_input')
def handle_input(data):
    """Handle user input to running process"""
    try:
        room_id = data.get('room_id')
        input_data = data.get('data', '')
        
        if room_id in running_processes:
            process = running_processes[room_id]['process']
            process.stdin.write(input_data)
            process.stdin.flush()
            print(f"[INPUT] Sent to process: {input_data.strip()}")
    except Exception as e:
        print(f"[ERROR] Sending input: {e}")

# --- Run App ---
if __name__ == '__main__':
    socketio.run(app, host="0.0.0.0", port=5055, debug=True)