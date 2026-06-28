// static/js/socket.js
// Connect to Socket.IO
const socket = io();

// Make socket available globally for other scripts
window.socket = socket;

socket.on('connect', () => {
  console.log('✓ Connected to server with socket ID:', socket.id);
  
  // Join the room immediately after connecting
  console.log('Joining room:', ROOM_ID, 'with role:', USER_ROLE);
  socket.emit('join', { 
    room_id: ROOM_ID,
    role: USER_ROLE 
  });
});

socket.on('disconnect', () => {
  console.log('✗ Disconnected from server');
});

socket.on('existing_participants', (data) => {
  console.log('Existing participants:', data);
});

socket.on('participant_list_updated', (data) => {
  console.log('Participants updated:', data);
});

socket.on('user_left', (data) => {
  console.log('User left:', data);
  // Handle user leaving
});

// Handle errors
socket.on('error', (error) => {
  console.error('Socket error:', error);
});

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
  module.exports = socket;
}