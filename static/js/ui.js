document.addEventListener('DOMContentLoaded', () => {
    // --- Element References ---
    const mainContainer = document.getElementById('main-container');
    const toggleEditorBtn = document.getElementById('toggleEditorBtn');
    const joinOverlay = document.getElementById('join-overlay');
    const joinBtn = document.getElementById('join-btn');
    const copyLinkBtn = document.getElementById('copyLinkBtn');
    const studentSelector = document.getElementById('studentSelector');
    const grantAccessBtn = document.getElementById('grantAccessBtn');
    const grantAllBtn = document.getElementById('grantAllBtn');
    const revokeAllBtn = document.getElementById('revokeAllBtn');
    const languageSelector = document.getElementById('languageSelector');
    let isEditorVisible = false;

    // --- Join & Copy Logic ---
    if (joinBtn) {
        joinBtn.addEventListener('click', async () => {
            await window.startMedia();
            joinOverlay.style.display = 'none';
            socket.emit('join', { room_id: ROOM_ID });
        });
    }
    if (copyLinkBtn) {
        copyLinkBtn.addEventListener('click', () => {
            const link = window.location.href;
            navigator.clipboard.writeText(link).then(() => {
                copyLinkBtn.innerText = 'Copied!';
                setTimeout(() => { copyLinkBtn.innerText = 'Copy Link' }, 2000);
            }).catch(() => window.prompt("Copy this link:", link));
        });
    }

    // --- Host/Teacher Logic ---
    if (USER_ROLE === 'teacher') {
        if (toggleEditorBtn) {
            toggleEditorBtn.addEventListener('click', () => {
                isEditorVisible = !isEditorVisible;
                socket.emit('toggle_editor_visibility', { room_id: ROOM_ID, is_visible: isEditorVisible });
            });
        }
        if (grantAccessBtn) {
            grantAccessBtn.addEventListener('click', () => {
                const sid = studentSelector.value;
                if (sid) socket.emit('grant_edit_access', { target_sid: sid });
            });
        }
        if (grantAllBtn) {
            grantAllBtn.addEventListener('click', () => socket.emit('grant_access_to_all', { room_id: ROOM_ID }));
        }
        if (revokeAllBtn) {
            revokeAllBtn.addEventListener('click', () => socket.emit('revoke_all_access', { room_id: ROOM_ID }));
        }
        if (languageSelector) {
            languageSelector.addEventListener('change', () => {
                const opt = languageSelector.options[languageSelector.selectedIndex];
                socket.emit('language_changed', { room_id: ROOM_ID, language_id: opt.value, mode: opt.dataset.mode });
            });
        }
    } else {
        if(languageSelector) languageSelector.disabled = true;
    }
    
    // --- Global Listeners ---
    socket.on('participant_list_updated', (data) => {
        if (USER_ROLE === 'teacher' && studentSelector) {
            studentSelector.innerHTML = '<option value="">Select a Student</option>';
            data.participants.forEach(p => {
                if (p.sid !== socket.id) {
                    const option = document.createElement('option');
                    option.value = p.sid;
                    option.innerText = p.name;
                    studentSelector.appendChild(option);
                }
            });
        }
    });
    socket.on('language_update', (data) => {
        if (editor) editor.setOption('mode', data.mode);
        if (languageSelector) languageSelector.value = data.language_id;
    });
    socket.on('editor_state_changed', (data) => {
        isEditorVisible = data.visible;
        mainContainer.classList.toggle('editor-visible', isEditorVisible);
        if (toggleEditorBtn) toggleEditorBtn.innerText = isEditorVisible ? 'Hide Editor' : 'Show Editor';
        if (editor) setTimeout(() => editor.refresh(), 100);
    });
});
