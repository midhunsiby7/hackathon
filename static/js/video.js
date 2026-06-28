window.startMedia = null; // Make functions globally accessible
window.editor = null;

document.addEventListener('DOMContentLoaded', () => {
    const myVideo = document.getElementById('myVideo');
    const remoteVideos = document.getElementById('remoteVideos');
    const toggleVideoBtn = document.getElementById('toggleVideoBtn');
    const toggleAudioBtn = document.getElementById('toggleAudioBtn');
    
    let myStream;
    const peerConnections = {};

    // --- UPDATED ICE Server Configuration with a TURN Server ---
    const config = {
        iceServers: [
            { urls: 'stun:stun.l.google.com:19302' }, // The STUN server we already had
            {
                urls: 'turn:openrelay.metered.ca:80', // A free, public TURN server
                username: 'openrelayproject',
                credential: 'openrelayproject'
            }
        ]
    };

    window.myStream = myStream;
    window.peerConnections = peerConnections;

    window.startMedia = async function() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
            myVideo.srcObject = stream;
            window.myStream = myStream = stream;
        } catch (e) {
            console.error('Error accessing media devices.', e);
            alert('Could not access your camera or microphone. Please check permissions.');
        }
    }

    function createPeerConnection(remoteSid) {
        const pc = new RTCPeerConnection(config);

        pc.onicecandidate = (event) => {
            if (event.candidate) {
                socket.emit('signal', { target_sid: remoteSid, signal_data: { type: 'ice-candidate', candidate: event.candidate } });
            }
        };

        pc.ontrack = (event) => {
            let remoteVideo = document.getElementById(`video-${remoteSid}`);
            if (!remoteVideo) {
                const wrapper = document.createElement('div');
                wrapper.id = `wrapper-${remoteSid}`;
                wrapper.className = 'video-wrapper';
                remoteVideo = document.createElement('video');
                remoteVideo.id = `video-${remoteSid}`;
                remoteVideo.autoplay = true;
                remoteVideo.playsInline = true; // CRITICAL for mobile, especially iOS
                wrapper.appendChild(remoteVideo);
                remoteVideos.appendChild(wrapper);
            }
            remoteVideo.srcObject = event.streams[0];
        };

        if (myStream) {
            myStream.getTracks().forEach(track => pc.addTrack(track, myStream));
        }
        
        peerConnections[remoteSid] = pc;
        return pc;
    }

    socket.on('existing_participants', async (data) => {
        for (const remoteSid of data.sids) {
            const pc = createPeerConnection(remoteSid);
            const offer = await pc.createOffer();
            await pc.setLocalDescription(offer);
            socket.emit('signal', { target_sid: remoteSid, signal_data: { type: 'offer', sdp: pc.localDescription } });
        }
    });

    socket.on('signal', async (signal_data) => {
        const remoteSid = signal_data.sender_sid;
        const pc = peerConnections[remoteSid] || createPeerConnection(remoteSid);
        if (signal_data.type === 'offer') {
            await pc.setRemoteDescription(new RTCSessionDescription(signal_data.sdp));
            const answer = await pc.createAnswer();
            await pc.setLocalDescription(answer);
            socket.emit('signal', { target_sid: remoteSid, signal_data: { type: 'answer', sdp: pc.localDescription } });
        } else if (signal_data.type === 'answer') {
            await pc.setRemoteDescription(new RTCSessionDescription(signal_data.sdp));
        } else if (signal_data.type === 'ice-candidate') {
            await pc.addIceCandidate(new RTCIceCandidate(signal_data.candidate));
        }
    });

    socket.on('user_left', ({ sid }) => {
        if (peerConnections[sid]) {
            peerConnections[sid].close();
            delete peerConnections[sid];
        }
        const remoteVideoWrapper = document.getElementById(`wrapper-${sid}`);
        if (remoteVideoWrapper) remoteVideoWrapper.remove();
    });

    if (toggleVideoBtn) {
        toggleVideoBtn.addEventListener('click', () => {
            if (myStream) {
                const track = myStream.getVideoTracks()[0];
                track.enabled = !track.enabled;
                toggleVideoBtn.innerText = track.enabled ? 'Video On' : 'Video Off';
            }
        });
    }
    if (toggleAudioBtn) {
        toggleAudioBtn.addEventListener('click', () => {
            if (myStream) {
                const track = myStream.getAudioTracks()[0];
                track.enabled = !track.enabled;
                toggleAudioBtn.innerText = track.enabled ? 'Audio On' : 'Audio Off';
            }
        });
    }
});