(() => {
    const college = window.CAMPUSAID_COLLEGE;
    const stateKey = `campusaid_lms_${college.id}`;
    const assistantKey = `campusaid_assistant_${college.id}`;
    const classroomStateKey = `campusaid_classroom_${college.id}`;
    const directMessagesKey = `campusaid_dm_${college.id}`;
    const viewedStoriesKey = `campusaid_viewed_stories_${college.id}`;
    const preferencesKey = `campusaid_preferences_${college.id}`;
    const socialStateKey = `campusaid_social_${college.id}`;
    const categories = ["All Posts", "Campus Life", "Internships", "Off-Campus Drives", "Startups"];
    const icons = {
        like: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"/></svg>',
        comment: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/></svg>',
        bookmark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M6 4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V21l-6-4-6 4V4.5Z"/></svg>',
        share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 10.6 6.8-4.2M8.6 13.4l6.8 4.2"/></svg>',
        play: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m9 6 10 6-10 6V6Z"/></svg>',
        upvote: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m7 14 5-5 5 5M12 9v12"/><path d="M5 3h14"/></svg>',
        reply: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 17 4 12l5-5"/><path d="M4 12h10a6 6 0 0 1 6 6v2"/></svg>',
        file: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/></svg>',
        chevron: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m6 9 6 6 6-6"/></svg>',
        add: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 5v14M5 12h14"/></svg>',
        more: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg>',
        sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></svg>',
        moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13Z"/></svg>',
    };

    const $ = (selector, root = document) => root.querySelector(selector);
    const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
    const create = (tag, className, text) => {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    };
    const apiFetch = (url, options = {}) => {
        const method = String(options.method || "GET").toUpperCase();
        const headers = new Headers(options.headers || {});
        if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
            const csrfMeta = document.querySelector('meta[name="csrf-token"]');
            if (!csrfMeta || !csrfMeta.content) {
                throw new Error("Your session has expired. Refresh the page and try again.");
            }
            headers.set("X-CSRF-Token", csrfMeta.content);
        }
        return fetch(url, {...options, headers, credentials: "same-origin"});
    };
    const readApiResponse = async (response, fallback) => {
        let result;
        try {
            result = await response.json();
        } catch (_error) {
            result = {};
        }
        if (!result || typeof result !== "object") result = {};
        if (!response.ok || result.status === "error") {
            throw new Error(typeof result.message === "string" ? result.message : fallback);
        }
        return result;
    };
    async function registerSocialItem(type, id, channelId = "") {
        const response = await apiFetch("/api/social/resources", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({type, id, channelId})
        });
        await readApiResponse(response, "Could not save this campus item.");
    }

    async function deleteSocialItem(type, id) {
        const response = await apiFetch(
            `/api/social/${type}/${encodeURIComponent(id)}`,
            {method: "DELETE"}
        );
        await readApiResponse(response, "Could not remove this campus item.");
    }

    async function loadServerState() {
        serverDataError = "";
        try {
            const response = await apiFetch("/api/classroom/groups");
            const result = await readApiResponse(response, "Could not load classroom groups.");
            serverGroups = Array.isArray(result.groups) ? result.groups : [];
        } catch (error) {
            serverGroups = [];
            serverDataError = error.message || "Could not load classroom groups.";
        }
        try {
            const response = await apiFetch("/api/classroom/channels");
            const result = await readApiResponse(response, "Could not load subject channels.");
            serverChannels = Array.isArray(result.channels) ? result.channels : [];
        } catch (error) {
            serverChannels = [];
            serverDataError = serverDataError || error.message || "Could not load subject channels.";
        }
        try {
            const response = await apiFetch("/api/social/deleted");
            const result = await readApiResponse(response, "Could not sync removed campus items.");
            deletedSocialItems = new Set((Array.isArray(result.items) ? result.items : []).map(item =>
                item.type === "message"
                    ? `message:${item.channelId}:${item.id}`
                    : `post:${item.id}`
            ));
        } catch (error) {
            serverDataError = serverDataError || error.message || "Could not sync removed campus items.";
        }
    }

    const addIcon = (node, name) => { node.innerHTML = icons[name]; };
    const iconFragment = name => {
        const template = document.createElement("template");
        template.innerHTML = icons[name];
        return template.content.cloneNode(true);
    };
    const initials = (name) => String(name || "").split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join("").toUpperCase();
    const roleClassName = role => {
        const value = String(role || "").toLowerCase();
        if (value.includes("admin")) return "role-admin";
        if (value.includes("senior") || value === "hod" || value.includes("head of department")) return "role-senior-faculty";
        if (value.includes("faculty")) return "role-faculty";
        if (value.includes("student")) return "role-student";
        if (value.includes("club")) return "role-club-lead";
        return "role-neutral";
    };
    const safeRead = (key, fallback) => {
        try {
            const value = JSON.parse(localStorage.getItem(key) || "null");
            return value && typeof value === "object" ? value : fallback;
        } catch (_error) {
            return fallback;
        }
    };
    const state = safeRead(stateKey, {posts: [], liked: {}, saved: [], joined: [], comments: {}, pinnedPosts: []});
    state.posts = Array.isArray(state.posts) ? state.posts : [];
    state.liked = state.liked && typeof state.liked === "object" ? state.liked : {};
    state.saved = Array.isArray(state.saved) ? state.saved : [];
    state.joined = Array.isArray(state.joined) ? state.joined : [];
    state.comments = state.comments && typeof state.comments === "object" ? state.comments : {};
    state.deletedPosts = Array.isArray(state.deletedPosts) ? state.deletedPosts : [];
    state.pinnedPosts = Array.isArray(state.pinnedPosts) ? state.pinnedPosts : [];
    const socialState = safeRead(socialStateKey, {following: [], requests: []});
    socialState.following = Array.isArray(socialState.following) ? socialState.following : [];
    socialState.requests = Array.isArray(socialState.requests) ? socialState.requests : [];
    let directMessageConversations = safeRead(directMessagesKey, []);
    directMessageConversations = Array.isArray(directMessageConversations)
        ? directMessageConversations.filter(conversation =>
            conversation && Array.isArray(conversation.participantIds) && Array.isArray(conversation.messages)
        )
        : [];
    const classroomState = safeRead(classroomStateKey, {
        groups: [],
        messages: {},
        deletedMessages: {},
        unreadCounts: {},
        expandedSubjects: {},
        subjectChannels: {},
        channelOverrides: {},
        deletedChannels: []
    });
    classroomState.groups = Array.isArray(classroomState.groups) ? classroomState.groups : [];
    classroomState.messages = classroomState.messages && typeof classroomState.messages === "object" ? classroomState.messages : {};
    classroomState.deletedMessages = classroomState.deletedMessages && typeof classroomState.deletedMessages === "object" ? classroomState.deletedMessages : {};
    classroomState.unreadCounts = classroomState.unreadCounts && typeof classroomState.unreadCounts === "object" ? classroomState.unreadCounts : {};
    classroomState.expandedSubjects = classroomState.expandedSubjects && typeof classroomState.expandedSubjects === "object" ? classroomState.expandedSubjects : {};
    classroomState.subjectChannels = classroomState.subjectChannels && typeof classroomState.subjectChannels === "object" ? classroomState.subjectChannels : {};
    classroomState.channelOverrides = classroomState.channelOverrides && typeof classroomState.channelOverrides === "object" ? classroomState.channelOverrides : {};
    classroomState.deletedChannels = Array.isArray(classroomState.deletedChannels) ? classroomState.deletedChannels : [];

    let data = null;
    let scope = "campus";
    let activeCategory = "All Posts";
    let activeView = ["feed", "classroom", "messages", "policy"].includes(window.CAMPUSAID_INITIAL_VIEW)
        ? window.CAMPUSAID_INITIAL_VIEW
        : "feed";
    if (activeView === "policy" && classroomRole() !== "admin") activeView = "feed";
    let initialized = false;
    let serverGroups = [];
    let serverChannels = [];
    let deletedSocialItems = new Set();
    let serverDataError = "";
    let activeProfile = null;
    let activeDMConversationId = null;
    const expandedCommentPostIds = new Set();
    let activePostManageTarget = null;
    let activeClassroomChannelId = null;
    let activeClassroomManageTarget = null;
    let pendingClassroomAttachment = null;
    let visibleStories = [];
    let activeStoryIndex = 0;
    let storyTimer = null;
    let assistant = safeRead(assistantKey, {messages: [], document: null, title: "New Chat"});
    assistant.messages = Array.isArray(assistant.messages) ? assistant.messages : [];
    const storedViewedStories = safeRead(viewedStoriesKey, []);
    const viewedStories = new Set(Array.isArray(storedViewedStories) ? storedViewedStories.filter(id => typeof id === "string") : []);
    const preferences = safeRead(preferencesKey, {announcements: true, reminders: true});
    preferences.announcements = preferences.announcements !== false;
    preferences.reminders = preferences.reminders !== false;

    function persist() {
        localStorage.setItem(stateKey, JSON.stringify(state));
    }

    function currentUser() {
        return window.CAMPUSAID_USER;
    }

    function roleLabel(role) {
        const labels = {
            student: "Student",
            faculty: "Faculty",
            senior_faculty: "Senior Faculty",
            hod: "Head of Department",
            admin: "Admin"
        };
        const normalized = String(role || "").toLowerCase().replace(/[\s-]+/g, "_");
        return labels[normalized] || String(role || "Campus member");
    }

    function roleRank(role) {
        const ranks = {student: 1, faculty: 2, senior_faculty: 3, hod: 3, admin: 4};
        const normalized = String(role || "").toLowerCase().replace(/[\s-]+/g, "_");
        return ranks[normalized] || 0;
    }

    function setTheme(theme) {
        document.documentElement.classList.toggle("dark", theme === "dark");
        localStorage.setItem("campusaid_theme", theme);
        renderThemeButtons();
    }

    function renderThemeButtons() {
        const dark = document.documentElement.classList.contains("dark");
        const themeButton = $("#theme-toggle");
        const settingsButton = $("#settings-theme-toggle");
        if (themeButton) {
            addIcon(themeButton, dark ? "sun" : "moon");
            themeButton.title = dark ? "Switch to light mode" : "Switch to dark mode";
            themeButton.setAttribute("aria-label", themeButton.title);
        }
        if (settingsButton) settingsButton.textContent = dark ? "Switch to light mode" : "Switch to dark mode";
    }

    function profileSlug(name) {
        return String(name || "campus-member")
            .toLowerCase()
            .normalize("NFKD")
            .replace(/[\u0300-\u036f]/g, "")
            .replace(/[^a-z0-9]+/g, ".")
            .replace(/^\.+|\.+$/g, "") || "campus-member";
    }

    function profileFor(name, role) {
        const profileName = String(name || "Campus member").trim();
        const people = data && Array.isArray(data.people) ? data.people : [];
        const person = people.find(item => item.name.toLowerCase() === profileName.toLowerCase());
        const post = data && Array.isArray(data.posts)
            ? data.posts.find(item => String(item.author || "").toLowerCase() === profileName.toLowerCase())
            : null;
        const resolvedRole = role || (person && person.role) || (post && post.role) || "Student";
        const roleId = String(resolvedRole).toLowerCase().replace(/[\s-]+/g, "_");
        const id = person ? person.id : `${college.id}:${profileSlug(profileName)}:${roleId}`;
        return {
            id,
            dmId: `${id}:${roleId}`,
            name: profileName,
            handle: person && person.handle ? person.handle : `@${profileSlug(profileName)}`,
            role: roleLabel(resolvedRole),
            roleValue: resolvedRole,
            university: college.name,
            campusId: person && person.campusId ? person.campusId : `CA-${profileSlug(profileName).replace(/\./g, "").slice(0, 8).toUpperCase()}`,
            email: person && person.email ? person.email : "Demo account",
            academicStanding: person && person.academicStanding
                ? person.academicStanding
                : roleRank(resolvedRole) >= 2 ? "Faculty in good standing" : "Good standing",
            followerCount: person ? Number(person.followerCount) || 0 : 0,
            followingCount: person ? Number(person.followingCount) || 0 : 0,
            isSelf: profileName.toLowerCase() === String(currentUser().name).toLowerCase()
                && roleId === String(currentUser().role).toLowerCase().replace(/[\s-]+/g, "_")
        };
    }

    function renderUserProfile(profile) {
        activeProfile = profile;
        const ownProfile = profile.isSelf;
        const postCount = getAllPosts().filter(post =>
            String(post.author || "").toLowerCase() === profile.name.toLowerCase()
        ).length;
        const following = socialState.following.includes(profile.id);
        const requested = socialState.requests.includes(profile.id);
        const followerCount = ownProfile
            ? (data.people || []).filter(person => person.followsCurrentUser).length
            : profile.followerCount + (following ? 1 : 0);
        const values = {
            "#id-user-name": profile.name,
            "#id-user-handle": profile.handle,
            "#id-user-role": profile.role,
            "#id-college-name": profile.university,
            "#id-college-short": profile.university,
            "#id-campus-code": profile.campusId,
            "#id-email": profile.email,
            "#id-academic-standing": profile.academicStanding,
            "#profile-post-count": String(postCount),
            "#profile-follower-count": String(followerCount),
            "#profile-following-count": String(ownProfile ? socialState.following.length : profile.followingCount)
        };
        Object.entries(values).forEach(([selector, value]) => {
            const node = $(selector);
            if (node) node.textContent = value;
        });
        const avatar = $("#id-avatar");
        if (avatar) avatar.textContent = initials(profile.name);
        const roleBadge = $("#id-user-role");
        if (roleBadge) roleBadge.className = `role-pill ${roleClassName(profile.role)}`;
        $("#id-title").textContent = ownProfile ? "Digital ID" : "Campus Profile";
        $("#profile-modal-actions").classList.toggle("hidden", ownProfile);
        $("#suggested-connections").classList.toggle("hidden", !ownProfile);
        $("#profile-follow-button").textContent = following ? "Following" : "Follow";
        $("#profile-follow-button").setAttribute("aria-pressed", String(following));
        $("#profile-request-button").textContent = requested ? "Request Sent" : "Send Request";
        $("#profile-request-button").setAttribute("aria-pressed", String(requested));
        $("#id-college-mark").textContent = initials(profile.university);
    }

    function renderProfile() {
        const name = currentUser().name;
        const role = currentUser().role;
        const avatarText = initials(name);
        ["#header-avatar", "#sidebar-avatar", "#composer-avatar", "#id-avatar"].forEach(selector => {
            const node = $(selector);
            if (node) node.textContent = avatarText;
        });
        const values = {
            "#header-name": name,
            "#account-menu-name": name,
            "#account-menu-role-college": `${roleLabel(role)} · ${college.name}`,
            "#sidebar-name": name,
            "#sidebar-role": roleLabel(role),
            "#settings-user-name": name,
            "#settings-role-college": `${role[0].toUpperCase() + role.slice(1)} · ${college.name}`,
            "#college-mark": initials(college.name),
            "#id-college-mark": initials(college.name),
            "#assistant-college-label": college.name
        };
        Object.entries(values).forEach(([selector, value]) => {
            const node = $(selector);
            if (node) node.textContent = value;
        });
        const currentProfile = profileFor(name, role);
        renderUserProfile(currentProfile);
        renderSuggestedConnections();
        const demoUserSwitch = $("#demo-user-switch");
        if (demoUserSwitch) demoUserSwitch.value = role;
    }

    function renderSuggestedConnections() {
        const list = $("#suggested-connection-list");
        if (!list) return;
        list.replaceChildren();
        const people = Array.isArray(data.people) ? data.people : [];
        const suggestions = people.filter(person => person.name !== currentUser().name);
        if (!suggestions.length) {
            list.append(create("p", "muted-copy", "No suggested connections are available."));
            return;
        }
        suggestions.forEach(person => {
            const row = create("article", "suggested-connection");
            const profile = profileFor(person.name, person.role);
            const avatar = create("button", "avatar avatar-small profile-trigger", initials(person.name));
            avatar.type = "button";
            avatar.setAttribute("aria-label", `View ${person.name}'s profile`);
            avatar.addEventListener("click", () => {
                renderUserProfile(profile);
                showModal("id-modal");
            });
            row.append(avatar);
            const details = create("div", "suggested-connection-copy");
            const nameLine = create("div", "suggested-connection-name");
            const nameButton = create("button", "profile-name-button", person.name);
            nameButton.type = "button";
            nameButton.addEventListener("click", () => {
                renderUserProfile(profile);
                showModal("id-modal");
            });
            nameLine.append(nameButton, create("span", `role-pill ${roleClassName(person.role)}`, person.role));
            details.append(nameLine, create("span", "suggested-connection-department", person.department));

            const actions = create("div", "suggested-connection-actions");
            const following = socialState.following.includes(person.id);
            const followButton = create("button", `button button-outline${following ? " connection-active" : ""}`, following ? "Following" : "Follow");
            followButton.type = "button";
            followButton.setAttribute("aria-pressed", String(following));
            followButton.addEventListener("click", () => {
                socialState.following = following
                    ? socialState.following.filter(id => id !== person.id)
                    : [...socialState.following, person.id];
                localStorage.setItem(socialStateKey, JSON.stringify(socialState));
                renderProfile();
            });

            const requested = socialState.requests.includes(person.id);
            const requestButton = create("button", "button button-outline connection-request", requested ? "Request Sent" : "Send Request");
            requestButton.type = "button";
            requestButton.setAttribute("aria-pressed", String(requested));
            requestButton.addEventListener("click", () => {
                socialState.requests = requested
                    ? socialState.requests.filter(id => id !== person.id)
                    : [...socialState.requests, person.id];
                localStorage.setItem(socialStateKey, JSON.stringify(socialState));
                renderProfile();
            });
            actions.append(followButton, requestButton);
            row.append(details, actions);
            list.append(row);
        });
    }

    function persistDirectMessages() {
        localStorage.setItem(directMessagesKey, JSON.stringify(directMessageConversations));
    }

    function currentUserId() {
        return profileFor(currentUser().name, currentUser().role).dmId;
    }

    function directMessageProfile(conversation, participantId) {
        const participant = conversation.participants.find(item => item.id === participantId);
        if (!participant) return null;
        return profileFor(participant.name, participant.role);
    }

    function visibleDirectMessageConversations() {
        const userId = currentUserId();
        return directMessageConversations
            .filter(conversation =>
                conversation.participantIds.includes(userId) && conversation.participantIds.length === 2
            )
            .sort((left, right) => {
                const leftTime = Date.parse(left.messages[left.messages.length - 1]?.createdAt || "") || 0;
                const rightTime = Date.parse(right.messages[right.messages.length - 1]?.createdAt || "") || 0;
                return rightTime - leftTime;
            });
    }

    function startDirectMessage(profile) {
        if (!profile || profile.dmId === currentUserId()) return;
        const userId = currentUserId();
        const participantIds = [userId, profile.dmId].sort();
        let conversation = directMessageConversations.find(item =>
            item.participantIds.length === 2
            && item.participantIds.includes(participantIds[0])
            && item.participantIds.includes(participantIds[1])
        );
        if (!conversation) {
            conversation = {
                id: `dm-${crypto.randomUUID()}`,
                participantIds,
                participants: [
                    {id: userId, name: currentUser().name, role: currentUser().role},
                    {id: profile.dmId, name: profile.name, role: profile.roleValue}
                ],
                messages: []
            };
            directMessageConversations.push(conversation);
            persistDirectMessages();
        }
        activeDMConversationId = conversation.id;
        activeView = "messages";
        renderView();
        $("#dm-message-input").focus();
    }

    function renderDirectMessages() {
        const list = $("#dm-conversation-list");
        const messageList = $("#dm-message-list");
        list.replaceChildren();
        messageList.replaceChildren();
        const conversations = visibleDirectMessageConversations();
        if (!conversations.some(item => item.id === activeDMConversationId)) {
            activeDMConversationId = conversations.length ? conversations[0].id : null;
        }
        if (!conversations.length) {
            list.append(create("p", "dm-empty-copy", "Start a private conversation from a campus profile."));
        }
        conversations.forEach(conversation => {
            const otherId = conversation.participantIds.find(id => id !== currentUserId());
            const contact = directMessageProfile(conversation, otherId);
            if (!contact) return;
            const latestMessage = conversation.messages[conversation.messages.length - 1];
            const button = create("button", `dm-conversation${conversation.id === activeDMConversationId ? " active" : ""}`);
            button.type = "button";
            button.setAttribute("aria-current", String(conversation.id === activeDMConversationId));
            const avatar = create("span", "avatar avatar-small", initials(contact.name));
            const copy = create("span", "dm-conversation-copy");
            copy.append(
                create("strong", "", contact.name),
                create("small", "", latestMessage ? String(latestMessage.text || "") : contact.role)
            );
            button.append(avatar, copy);
            button.addEventListener("click", () => {
                activeDMConversationId = conversation.id;
                renderDirectMessages();
            });
            list.append(button);
        });

        const activeConversation = conversations.find(item => item.id === activeDMConversationId);
        const input = $("#dm-message-input");
        const sendButton = $("#dm-send-button");
        const profileButton = $("#dm-view-profile");
        if (!activeConversation) {
            $("#dm-thread-avatar").textContent = "";
            $("#dm-thread-name").textContent = "Select a conversation";
            $("#dm-thread-handle").textContent = "";
            input.disabled = true;
            sendButton.disabled = true;
            profileButton.classList.add("hidden");
            messageList.append(create("div", "dm-empty-state", "Choose a conversation or open a profile to send a message."));
            return;
        }
        const otherId = activeConversation.participantIds.find(id => id !== currentUserId());
        const contact = directMessageProfile(activeConversation, otherId);
        if (!contact) return;
        $("#dm-thread-avatar").textContent = initials(contact.name);
        $("#dm-thread-name").textContent = contact.name;
        $("#dm-thread-handle").textContent = `${contact.handle} · ${contact.role}`;
        input.disabled = false;
        sendButton.disabled = false;
        profileButton.classList.remove("hidden");
        profileButton.onclick = () => {
            renderUserProfile(contact);
            showModal("id-modal");
        };
        if (!activeConversation.messages.length) {
            messageList.append(create("div", "dm-empty-state", `This is the start of your conversation with ${contact.name}.`));
        }
        activeConversation.messages.forEach(message => {
            if (!activeConversation.participantIds.includes(message.senderId)) return;
            const row = create("div", `dm-message-row${message.senderId === currentUserId() ? " own" : ""}`);
            const bubble = create("p", "dm-message-bubble", String(message.text || ""));
            const time = create("time", "dm-message-time", classroomTime(message.createdAt));
            row.append(bubble, time);
            messageList.append(row);
        });
        messageList.scrollTop = messageList.scrollHeight;
    }

    function getAllPosts() {
        return [...state.posts, ...data.posts];
    }

    function scopedPosts() {
        const deleted = new Set(state.deletedPosts);
        return getAllPosts()
            .filter(post => !deleted.has(post.id)
                && !deletedSocialItems.has(`post:${post.id}`)
                && (scope === "all" || post.collegeId === college.id))
            .sort((left, right) => Number(state.pinnedPosts.includes(right.id)) - Number(state.pinnedPosts.includes(left.id)));
    }

    function getVisibleStories() {
        return data.stories.filter(story => scope === "campus"
            ? story.collegeId === college.id && (story.kind === "admin" || story.kind === "club")
            : story.kind === "partner" || story.kind === "company");
    }

    function renderStories() {
        const tray = $("#stories-tray");
        tray.replaceChildren();
        visibleStories = getVisibleStories();
        visibleStories.forEach(story => {
            const button = create("button", "story");
            button.type = "button";
            button.setAttribute("aria-label", `Open story from ${story.name}`);
            const ring = create("span", `story-ring${viewedStories.has(story.id) ? " viewed" : ""}`);
            const avatar = create("span", "story-avatar", story.initials || initials(story.name));
            ring.append(avatar);
            const name = create("span", "story-name", story.name);
            button.append(ring, name);
            button.addEventListener("click", () => openStory(story.id));
            tray.append(button);
        });
        if (!visibleStories.length) tray.append(create("p", "muted-copy", "No stories in this feed yet."));
    }

    function openStory(storyId) {
        activeStoryIndex = visibleStories.findIndex(story => story.id === storyId);
        if (activeStoryIndex < 0) return;
        showModal("story-viewer-modal");
        renderStory();
    }

    function renderStory() {
        if (storyTimer) window.clearTimeout(storyTimer);
        const story = visibleStories[activeStoryIndex];
        if (!story) {
            closeModal();
            return;
        }
        viewedStories.add(story.id);
        localStorage.setItem(viewedStoriesKey, JSON.stringify(Array.from(viewedStories)));
        renderStories();

        $("#story-viewer-avatar").textContent = story.initials || initials(story.name);
        $("#story-viewer-name").textContent = story.name;
        $("#story-viewer-label").textContent = story.label || "Campus story";
        $("#story-frame-text").textContent = story.text;
        $("#story-frame").classList.toggle("video", story.mediaType === "video" || story.kind === "company");
        $("#story-play-mark").classList.toggle("hidden", !(story.mediaType === "video" || story.kind === "company"));
        $("#story-previous").disabled = activeStoryIndex === 0;
        $("#story-next").setAttribute("aria-label", activeStoryIndex === visibleStories.length - 1 ? "Close stories" : "Next story");

        const progress = $("#story-progress");
        progress.replaceChildren();
        const fill = create("span", "story-progress-fill");
        progress.append(fill);
        storyTimer = window.setTimeout(() => {
            if (activeStoryIndex < visibleStories.length - 1) {
                activeStoryIndex += 1;
                renderStory();
            } else {
                closeModal();
            }
        }, 6000);
    }

    function renderFilters() {
        const row = $("#category-filters");
        row.replaceChildren();
        categories.forEach(category => {
            const button = create("button", `filter-chip${activeCategory === category ? " active" : ""}`, category);
            button.type = "button";
            button.setAttribute("aria-pressed", String(activeCategory === category));
            button.addEventListener("click", () => {
                activeCategory = category;
                activeView = "feed";
                updateActiveNavigation();
                renderFilters();
                renderFeed();
                renderFeedHeading();
            });
            row.append(button);
        });
    }

    function getPostComments(post) {
        return [...(Array.isArray(post.comments) ? post.comments : []), ...(state.comments[post.id] || [])];
    }

    function profileTrigger(name, role, label, className) {
        const profile = profileFor(name, role);
        const button = create("button", className || "profile-name-button", label);
        button.type = "button";
        button.setAttribute("aria-label", `View ${profile.name}'s profile`);
        button.addEventListener("click", () => {
            renderUserProfile(profile);
            showModal("id-modal");
        });
        return button;
    }

    function renderInlineComments(post) {
        const tray = create("section", "inline-comment-tray");
        tray.setAttribute("aria-label", `Comments on ${post.author}'s post`);
        const list = create("div", "inline-comment-list");
        const comments = getPostComments(post);
        if (!comments.length) list.append(create("p", "muted-copy", "Start the conversation."));
        comments.forEach(comment => {
            const commentRole = comment.role || (data.people || []).find(person =>
                person.name.toLowerCase() === String(comment.author || "").toLowerCase()
            )?.role || "Student";
            const item = create("article", "inline-comment-item");
            const avatar = profileTrigger(comment.author, commentRole, initials(comment.author), "avatar avatar-small profile-trigger");
            const body = create("div", "inline-comment-body");
            const heading = create("div", "inline-comment-heading");
            const author = profileTrigger(comment.author, commentRole, comment.author, "profile-name-button");
            heading.append(
                author,
                create("span", `role-pill ${roleClassName(commentRole)}`, roleLabel(commentRole)),
                create("time", "inline-comment-time", comment.createdAt ? classroomTime(comment.createdAt) : "Recent")
            );
            body.append(heading, create("p", "inline-comment-text", String(comment.text || "")));
            item.append(avatar, body);
            list.append(item);
        });
        const form = create("form", "inline-comment-form");
        const input = create("input");
        input.maxLength = 400;
        input.autocomplete = "off";
        input.placeholder = "Add a comment...";
        input.setAttribute("aria-label", "Write a comment");
        const submit = create("button", "button button-primary", "Comment");
        submit.type = "submit";
        form.append(input, submit);
        form.addEventListener("submit", event => {
            event.preventDefault();
            const text = input.value.trim();
            if (!text) return;
            state.comments[post.id] = state.comments[post.id] || [];
            state.comments[post.id].push({
                author: currentUser().name,
                role: currentUser().role,
                text,
                createdAt: new Date().toISOString()
            });
            persist();
            renderFeed();
            const updatedInput = document.getElementById(`comment-input-${post.id}`);
            if (updatedInput) updatedInput.focus();
        });
        input.id = `comment-input-${post.id}`;
        tray.append(list, form);
        return tray;
    }

    function safeMediaSource(value) {
        const source = typeof value === "string" ? value : value && typeof value.url === "string" ? value.url : "";
        if (!source.trim()) return "";
        try {
            const url = new URL(source.trim(), window.location.href);
            return url.protocol === "https:" || url.origin === window.location.origin ? url.href : "";
        } catch (_error) {
            return "";
        }
    }

    function renderPostMedia(post) {
        const imageSource = safeMediaSource(post.image);
        const videoSource = safeMediaSource(post.video);
        if (!imageSource && !videoSource) return null;
        const frame = create("div", `post-media${post.aspectRatio === "4:3" ? " media-4-3" : " media-16-9"}`);
        const alt = String(post.imageAlt || `${post.author || "Campus member"} shared media`);
        if (videoSource) {
            const video = create("video", "post-media-video");
            video.controls = true;
            video.preload = "metadata";
            video.src = videoSource;
            if (imageSource) video.poster = imageSource;
            video.setAttribute("aria-label", alt);
            frame.append(video);
        } else {
            const image = create("img", "post-media-image");
            image.src = imageSource;
            image.alt = alt;
            image.loading = "lazy";
            frame.append(image);
        }
        return frame;
    }

    function renderPost(post) {
        const card = create("article", "post-card card");
        if (post.verified || ["Off-Campus Drives", "Startups"].includes(post.category)) {
            card.classList.add("verified-feed-item");
        }
        const header = create("div", "post-header");
        const avatar = profileTrigger(post.author, post.role, initials(post.author), "avatar profile-trigger");
        const authorWrap = create("div", "post-author");
        const authorLine = create("div", "post-author-line");
        const roleLabel = String(post.role || "Community");
        authorLine.append(
            profileTrigger(post.author, roleLabel, post.author, "profile-name-button post-author-name"),
            create("span", `role-pill post-role ${roleClassName(roleLabel)}`, roleLabel.toLowerCase() === "club" ? "Club Lead" : roleLabel),
            create("span", "post-time", `${post.university} · ${post.time}`)
        );
        authorWrap.append(authorLine);
        header.append(avatar, authorWrap);
        const pinned = state.pinnedPosts.includes(post.id);
        if (pinned) header.append(create("span", "post-pinned-label", "Pinned"));
        if (canDeletePost(post) || canPinPost()) {
            const menuWrap = create("div", "post-menu");
            const trigger = create("button", "icon-button post-more");
            trigger.type = "button";
            trigger.setAttribute("aria-label", "Post actions");
            trigger.setAttribute("aria-haspopup", "menu");
            trigger.setAttribute("aria-expanded", "false");
            trigger.append(iconFragment("more"));
            const menu = create("div", "post-menu-dropdown hidden");
            menu.setAttribute("role", "menu");
            if (canDeletePost(post)) {
                const deleteButton = create("button", "danger-action", classroomRole() === "admin" ? "Take Down Post" : "Delete Post");
                deleteButton.type = "button";
                deleteButton.setAttribute("role", "menuitem");
                deleteButton.addEventListener("click", event => {
                    event.stopPropagation();
                    menu.classList.add("hidden");
                    trigger.setAttribute("aria-expanded", "false");
                    openPostDeleteDialog(post);
                });
                menu.append(deleteButton);
            }
            if (canPinPost()) {
                const pinButton = create("button", "", pinned ? "Unpin Post" : "Pin Post");
                pinButton.type = "button";
                pinButton.setAttribute("role", "menuitem");
                pinButton.addEventListener("click", event => {
                    event.stopPropagation();
                    if (!canPinPost()) return;
                    state.pinnedPosts = pinned
                        ? state.pinnedPosts.filter(id => id !== post.id)
                        : [...state.pinnedPosts, post.id];
                    persist();
                    renderFeed();
                });
                menu.append(pinButton);
            }
            trigger.addEventListener("click", event => {
                event.stopPropagation();
                $$(".post-menu-dropdown").forEach(otherMenu => otherMenu.classList.add("hidden"));
                $$(".post-more").forEach(otherTrigger => otherTrigger.setAttribute("aria-expanded", "false"));
                const open = menu.classList.toggle("hidden");
                trigger.setAttribute("aria-expanded", String(!open));
            });
            menuWrap.append(trigger, menu);
            header.append(menuWrap);
        }

        const bodyText = String(post.text || "").trim();
        const body = bodyText ? create("p", "post-text", bodyText) : null;
        const media = renderPostMedia(post);
        const actions = create("div", "post-actions");
        const liked = Boolean(state.liked[post.id]);
        const likeButton = create("button", `post-action${liked ? " active like-liked" : ""}`);
        likeButton.type = "button";
        likeButton.setAttribute("aria-pressed", String(liked));
        const likeCount = create("span", "like-count tabular-nums", String((Number(post.likes) || 0) + (liked ? 1 : 0)));
        likeButton.append(iconFragment("like"), likeCount);
        likeButton.addEventListener("click", () => {
            state.liked[post.id] = !state.liked[post.id];
            const nextLiked = Boolean(state.liked[post.id]);
            likeButton.classList.toggle("active", nextLiked);
            likeButton.classList.toggle("like-liked", nextLiked);
            likeButton.setAttribute("aria-pressed", String(nextLiked));
            likeCount.textContent = String((Number(post.likes) || 0) + (nextLiked ? 1 : 0));
            likeButton.classList.remove("like-pop");
            void likeButton.offsetWidth;
            likeButton.classList.add("like-pop");
            persist();
        });

        const commentCount = getPostComments(post).length;
        const commentsExpanded = expandedCommentPostIds.has(post.id);
        const commentsButton = create("button", `post-action${commentsExpanded ? " active" : ""}`);
        commentsButton.type = "button";
        commentsButton.setAttribute("aria-expanded", String(commentsExpanded));
        commentsButton.append(iconFragment("comment"), create("span", "", `Comment${commentCount ? ` · ${commentCount}` : ""}`));
        commentsButton.addEventListener("click", () => {
            if (commentsExpanded) expandedCommentPostIds.delete(post.id);
            else expandedCommentPostIds.add(post.id);
            renderFeed();
            if (!commentsExpanded) document.getElementById(`comment-input-${post.id}`)?.focus();
        });

        const saved = state.saved.includes(post.id);
        const bookmarkButton = create("button", `post-action${saved ? " active" : ""}`);
        bookmarkButton.type = "button";
        bookmarkButton.setAttribute("aria-pressed", String(saved));
        bookmarkButton.append(iconFragment("bookmark"), create("span", "", saved ? "Saved" : "Save"));
        bookmarkButton.addEventListener("click", () => {
            state.saved = saved ? state.saved.filter(id => id !== post.id) : [...state.saved, post.id];
            persist();
            renderFeed();
        });

        const shareButton = create("button", "post-action share-action");
        shareButton.type = "button";
        shareButton.append(iconFragment("share"), create("span", "", "Share"));
        shareButton.addEventListener("click", () => sharePost(post));
        actions.append(likeButton, commentsButton, bookmarkButton, shareButton);
        card.append(header);
        if (body) card.append(body);
        if (media) card.append(media);
        card.append(actions);
        if (commentsExpanded) card.append(renderInlineComments(post));
        return card;
    }

    function renderFeed() {
        if (activeView === "policy") return;
        if (activeView === "messages") {
            renderDirectMessages();
            return;
        }
        if (activeView === "classroom") {
            renderClassroomWorkspace();
            return;
        }
        const feed = $("#feed-list");
        feed.replaceChildren();
        const query = $("#feed-search").value.trim().toLowerCase();
        let posts = scopedPosts();
        if (activeCategory !== "All Posts") posts = posts.filter(post => post.category === activeCategory);
        if (activeView === "notices") posts = posts.filter(post => post.category === "University Notices");
        if (activeView === "academics") posts = posts.filter(post => /exam|academic|course|class|deadline|assessment|scholarship/i.test(`${post.text} ${post.category}`));
        if (query) posts = posts.filter(post => `${post.author} ${post.university} ${post.category} ${post.text}`.toLowerCase().includes(query));

        if (activeView === "fees") {
            renderFees(feed);
            return;
        }
        if (activeView === "academics") renderAcademicSummary(feed);
        if (!posts.length) {
            feed.append(create("div", "empty-state card", query ? "No posts match your search." : "Nothing to show here yet."));
            return;
        }
        posts.forEach(post => feed.append(renderPost(post)));
    }

    function renderAcademicSummary(feed) {
        const card = create("section", "card route-card");
        card.append(create("p", "eyebrow", "ACADEMIC PLANNER"), create("h2", "", "Upcoming deadlines"));
        const list = create("div", "utility-list");
        data.deadlines.forEach(deadline => list.append(renderDeadline(deadline)));
        card.append(list);
        feed.append(card);
    }

    function renderDeadline(deadline) {
        const item = create("div", "deadline-item");
        const date = create("span", "date-tile");
        date.append(create("strong", "", deadline.date), create("small", "", deadline.month));
        const copy = create("span", "deadline-copy");
        copy.append(create("strong", "", deadline.title), create("small", "", deadline.detail));
        item.append(date, copy);
        return item;
    }

    function classroomSubjects() {
        return data.classroom && Array.isArray(data.classroom.subjects) ? data.classroom.subjects : [];
    }

    function classroomRole() {
        return String(currentUser().role || "student").toLowerCase().replace(/[\s-]+/g, "_");
    }

    function ownsContent(author, role) {
        return author === currentUser().name
            && (!role || String(role).toLowerCase().replace(/[\s-]+/g, "_") === classroomRole());
    }

    function canDeletePost(post) {
        const actorRank = roleRank(classroomRole());
        const ownerRank = roleRank(post.role);
        return classroomRole() === "admin"
            || ownsContent(post.author, post.role)
            || ([2, 3].includes(actorRank) && ownerRank >= 1 && ownerRank < actorRank);
    }

    function canPinPost() {
        return roleRank(classroomRole()) >= 2;
    }

    function canManageSubject(subjectId) {
        return roleRank(classroomRole()) >= 2
            && classroomSubjects().some(item => item.id === subjectId);
    }

    function canManageGroup(channel) {
        return false;
    }

    function canManageSubjectChannel(channel) {
        return roleRank(classroomRole()) >= 2
            && Boolean(!channel.isGroup && channel.isCustom && canManageSubject(channel.subjectId));
    }

    function canManageClassroomChannel(channel) {
        return channel.isGroup ? canManageGroup(channel) : canManageSubjectChannel(channel);
    }

    function canPinMessage(channel) {
        return roleRank(classroomRole()) >= 2
            && Boolean(!channel.isGroup && canManageSubject(channel.subjectId));
    }

    function canDeleteMessage(channel, message) {
        if (classroomRole() === "admin") {
            return !channel.isGroup
                || channel.visibility === "public";
        }
        return ownsContent(message.author, message.role)
            || ([2, 3].includes(roleRank(classroomRole()))
                && roleRank(message.role) >= 1
                && roleRank(message.role) < roleRank(classroomRole()));
    }

    function openPostDeleteDialog(post) {
        if (!canDeletePost(post)) return;
        activePostManageTarget = post;
        const takingDown = classroomRole() === "admin";
        $("#post-confirm-title").textContent = takingDown ? "Take down this post?" : "Delete this post?";
        $("#post-confirm-message").textContent = takingDown
            ? "This post will be removed from the campus feed."
            : "This post will be removed from your campus feed.";
        $("#post-confirm-delete").textContent = takingDown ? "Take Down" : "Delete Post";
        showModal("post-confirm-modal");
    }

    function isReadOnlyChannel(channel) {
        return channel.readOnly === true
            || channel.type === "read_only"
            || channel.type === "announcement"
            || String(channel.name || "").toLowerCase() === "announcements";
    }

    function classroomChannels() {
        const deleted = new Set(classroomState.deletedChannels);
        const withOverride = channel => ({
            ...channel,
            ...(classroomState.channelOverrides[channel.id] || {})
        });
        const subjectChannels = classroomSubjects().flatMap(subject => {
            const localChannels = (Array.isArray(subject.channels) ? subject.channels : [])
                .concat(Array.isArray(classroomState.subjectChannels[subject.id]) ? classroomState.subjectChannels[subject.id] : []);
            const channelsById = new Map();
            localChannels
                .concat(serverChannels.filter(channel => channel.subjectId === subject.id))
                .forEach(channel => channelsById.set(channel.id, {...channelsById.get(channel.id), ...channel}));
            return Array.from(channelsById.values())
                .filter(channel => !deleted.has(channel.id))
                .map(channel => ({
                    ...withOverride(channel),
                    category: subject.name,
                    subjectId: subject.id,
                    isGroup: false,
                    isCustom: channel.isCustom === true
                }));
        });
        const groupMap = new Map();
        const seededGroups = data.classroom && Array.isArray(data.classroom.groups) ? data.classroom.groups : [];
        seededGroups.concat(classroomState.groups, serverGroups).forEach(channel => {
            const previous = groupMap.get(channel.id) || {};
            groupMap.set(channel.id, {
                ...previous,
                ...channel,
                messages: channel.messages && channel.messages.length ? channel.messages : previous.messages || []
            });
        });
        const groups = Array.from(groupMap.values())
            .filter(channel => !deleted.has(channel.id) && privateGroupAccessible(channel))
            .map(channel => ({
                ...withOverride(channel),
                visibility: channel.visibility || "public",
                category: "Student groups",
                isGroup: true
            }));
        return subjectChannels.concat(groups);
    }

    function privateGroupAccessible(channel) {
        if (channel.visibility !== "private") return true;
        const serverGroup = serverGroups.find(group => group.id === channel.id);
        return classroomRole() === "student"
            && Boolean(serverGroup && serverGroup.members.some(member => member.name === currentUser().name));
    }

    function persistClassroom() {
        localStorage.setItem(classroomStateKey, JSON.stringify(classroomState));
    }

    function classroomMessages(channel) {
        const messages = Array.isArray(classroomState.messages[channel.id])
            ? classroomState.messages[channel.id]
            : JSON.parse(JSON.stringify(Array.isArray(channel.messages) ? channel.messages : []));
        const deleted = new Set(classroomState.deletedMessages[channel.id] || []);
        return messages.filter(message => !deleted.has(message.id)
            && !deletedSocialItems.has(`message:${channel.id}:${message.id}`));
    }

    function persistClassroomMessages(channel, messages) {
        classroomState.messages[channel.id] = messages;
        persistClassroom();
    }

    function classroomRoleLabel(role) {
        const value = String(role || "student");
        if (value.toLowerCase() === "ta") return "TA";
        return roleLabel(value);
    }

    function classroomTime(value) {
        const date = new Date(value);
        return Number.isNaN(date.getTime())
            ? "Just now"
            : date.toLocaleTimeString([], {hour: "numeric", minute: "2-digit"});
    }

    function renderClassroomWorkspace() {
        const channels = classroomChannels();
        if (!channels.length) {
            $("#classroom-channel-list").replaceChildren(create("p", "classroom-muted", serverDataError || "No channels are configured for this university."));
            $("#classroom-message-feed").replaceChildren();
            return;
        }
        if (!channels.some(channel => channel.id === activeClassroomChannelId)) {
            activeClassroomChannelId = channels[0].id;
            classroomState.unreadCounts[activeClassroomChannelId] = 0;
            persistClassroom();
        }
        const channel = channels.find(item => item.id === activeClassroomChannelId);
        renderClassroomChannelList();
        $("#classroom-active-channel").textContent = channel.isGroup
            ? `#${channel.name}`
            : `${channel.category} · #${channel.name}`;
        $("#classroom-channel-topic").textContent = channel.topic || "Discussion for this channel.";
        const readOnly = classroomRole() === "student" && isReadOnlyChannel(channel);
        $("#classroom-composer").classList.toggle("hidden", readOnly);
        $("#classroom-readonly-notice").classList.toggle("hidden", !readOnly);
        renderClassroomMessages(channel);
        renderClassroomDrawer(channel);
        renderClassroomAttachmentPreview();
    }

    function renderClassroomChannelList() {
        const list = $("#classroom-channel-list");
        list.replaceChildren();
        classroomSubjects().forEach(subject => {
            const section = create("section", "classroom-channel-section");
            const expanded = !Object.prototype.hasOwnProperty.call(classroomState.expandedSubjects, subject.id)
                || classroomState.expandedSubjects[subject.id] !== false;
            const toggle = create("button", "classroom-section-toggle");
            toggle.type = "button";
            toggle.setAttribute("aria-expanded", String(expanded));
            toggle.append(iconFragment("chevron"), create("span", "classroom-section-name", subject.name));
            const sectionHeading = create("div", "classroom-section-heading");
            sectionHeading.append(toggle);
            if (canManageSubject(subject.id)) {
                const addChannel = create("button", "classroom-inline-action");
                addChannel.type = "button";
                addChannel.setAttribute("aria-label", `Add channel to ${subject.name}`);
                addChannel.title = "Add channel";
                addChannel.append(iconFragment("add"));
                addChannel.addEventListener("click", () => openClassroomChannelDialog(subject));
                sectionHeading.append(addChannel);
            }
            const items = create("div", "classroom-channel-items");
            items.hidden = !expanded;
            classroomChannels()
                .filter(channel => !channel.isGroup && channel.subjectId === subject.id)
                .forEach(channel => items.append(renderClassroomChannelButton(channel)));
            toggle.addEventListener("click", () => {
                classroomState.expandedSubjects[subject.id] = !expanded;
                persistClassroom();
                renderClassroomChannelList();
            });
            section.append(sectionHeading, items);
            list.append(section);
        });

        const groupHeading = create("div", "classroom-section-heading classroom-groups-heading");
        groupHeading.append(create("p", "eyebrow classroom-group-heading", "STUDENT GROUPS"));
        if (classroomRole() === "student") {
            const actionWrap = create("div", "classroom-group-actions");
            const more = create("button", "classroom-more-button");
            more.type = "button";
            more.setAttribute("aria-label", "Group actions");
            more.setAttribute("aria-haspopup", "menu");
            more.setAttribute("aria-expanded", "false");
            more.append(iconFragment("more"));
            const menu = create("div", "classroom-channel-menu hidden");
            [
                ["Create Group", () => showModal("classroom-group-modal")],
                ["Join with Code", () => showModal("classroom-join-modal")]
            ].forEach(([label, action]) => {
                const item = create("button", "", label);
                item.type = "button";
                item.setAttribute("role", "menuitem");
                item.addEventListener("click", event => {
                    event.stopPropagation();
                    menu.classList.add("hidden");
                    more.setAttribute("aria-expanded", "false");
                    action();
                });
                menu.append(item);
            });
            more.addEventListener("click", event => {
                event.stopPropagation();
                const open = menu.classList.toggle("hidden");
                more.setAttribute("aria-expanded", String(!open));
            });
            actionWrap.append(more, menu);
            groupHeading.append(actionWrap);
        }
        list.append(groupHeading);
        const groupChannels = classroomChannels().filter(channel => channel.isGroup);
        groupChannels.forEach(channel => list.append(renderClassroomChannelButton(channel)));
        if (!groupChannels.length) list.append(create("p", "classroom-muted", "Create a study group to get started."));
        if (serverDataError) list.append(create("p", "classroom-error", serverDataError));
    }

    function renderClassroomChannelButton(channel) {
        const row = create("div", "classroom-channel-row");
        const button = create("button", `classroom-channel${channel.id === activeClassroomChannelId ? " active" : ""}`);
        button.type = "button";
        button.setAttribute("aria-current", String(channel.id === activeClassroomChannelId));
        button.append(create("span", "classroom-channel-hash", "#"), create("span", "classroom-channel-label", channel.name));
        const unread = Object.prototype.hasOwnProperty.call(classroomState.unreadCounts, channel.id)
            ? Number(classroomState.unreadCounts[channel.id]) || 0
            : Number(channel.unread) || 0;
        if (unread > 0) {
            button.append(create("span", `classroom-unread${unread > 1 ? " count" : ""}`, unread > 1 ? String(Math.min(unread, 99)) : ""));
        }
        button.addEventListener("click", () => {
            activeClassroomChannelId = channel.id;
            classroomState.unreadCounts[channel.id] = 0;
            $("#classroom-shell").classList.remove("channels-open");
            persistClassroom();
            renderClassroomWorkspace();
        });
        row.append(button);

        const canManage = canManageClassroomChannel(channel);
        if (canManage) {
            const actions = create("div", "classroom-channel-actions");
            const more = create("button", "classroom-more-button");
            more.type = "button";
            more.setAttribute("aria-label", `Manage #${channel.name}`);
            more.title = "Channel actions";
            more.append(iconFragment("more"));
            const menu = create("div", "classroom-channel-menu hidden");
            [
                ["Edit Topic / Rename", () => openClassroomEditDialog(channel)],
                ["Delete", () => openClassroomDeleteDialog({kind: "channel", channel})]
            ].forEach(([label, action]) => {
                const item = create("button", "", label);
                item.type = "button";
                item.addEventListener("click", event => {
                    event.stopPropagation();
                    menu.classList.add("hidden");
                    action();
                });
                menu.append(item);
            });
            more.addEventListener("click", event => {
                event.stopPropagation();
                $$(".classroom-channel-menu").forEach(otherMenu => otherMenu.classList.add("hidden"));
                menu.classList.toggle("hidden");
            });
            actions.append(more, menu);
            row.append(actions);
        }
        return row;
    }

    function renderClassroomMessages(channel) {
        const feed = $("#classroom-message-feed");
        feed.replaceChildren();
        const messages = classroomMessages(channel).slice().sort((left, right) =>
            (Date.parse(left.createdAt) || 0) - (Date.parse(right.createdAt) || 0)
        );
        if (!messages.length) {
            const empty = create("div", "classroom-empty");
            empty.append(create("h3", "", "Start this conversation"), create("p", "", "Share a question, a useful resource, or a quick update with this channel."));
            feed.append(empty);
            return;
        }

        let group = null;
        let groupAuthor = "";
        let groupTime = 0;
        messages.forEach(message => {
            const authorKey = `${message.author || "Campus member"}:${message.role || "Student"}`;
            const messageTime = Date.parse(message.createdAt) || 0;
            if (!group || authorKey !== groupAuthor || messageTime - groupTime > 5 * 60 * 1000) {
                group = create("article", "classroom-message-group");
                const author = String(message.author || "Campus member");
                group.append(profileTrigger(
                    author,
                    message.role || "Student",
                    initials(author),
                    "classroom-message-avatar profile-trigger"
                ));
                const content = create("div", "classroom-message-content");
                const heading = create("div", "classroom-message-author");
                heading.append(profileTrigger(
                    author,
                    message.role || "Student",
                    author,
                    "profile-name-button classroom-message-name"
                ));
                const authorRole = String(message.role || "student").toLowerCase();
                const isCreator = Boolean(channel.isGroup && channel.creator && channel.creator === author);
                if (authorRole !== "student" || isCreator) {
                    heading.append(create("span", `classroom-role role-pill ${roleClassName(authorRole)}${isCreator ? " creator" : ""}`, isCreator ? "Creator" : classroomRoleLabel(authorRole)));
                }
                content.append(heading);
                group.append(content);
                feed.append(group);
                groupAuthor = authorKey;
            }
            groupTime = messageTime;
            const messageContent = group.lastElementChild;
            const item = create("div", "classroom-message-item");
            const meta = create("div", "classroom-message-meta");
            meta.append(create("time", "classroom-message-time", classroomTime(message.createdAt)));
            if (message.pinned) meta.append(create("span", "classroom-pin-label", "Pinned announcement"));
            item.append(meta, create("p", "classroom-message-body", String(message.text || "")));

            if (message.attachment && message.attachment.name) {
                const attachment = create("div", "classroom-message-attachment");
                attachment.append(iconFragment("file"), create("span", "", String(message.attachment.name)));
                item.append(attachment);
            }

            const tools = create("div", "classroom-message-tools");
            const voters = Array.isArray(message.voters) ? message.voters : [];
            const userKey = `${classroomRole()}:${currentUser().name}`;
            const upvote = create("button", "classroom-tool-button");
            upvote.type = "button";
            upvote.setAttribute("aria-pressed", String(voters.includes(userKey)));
            upvote.append(iconFragment("upvote"), create("span", "", `Upvote · ${Number(message.upvotes) || 0}`));
            upvote.addEventListener("click", () => {
                const currentMessages = classroomMessages(channel);
                const currentMessage = currentMessages.find(candidate => candidate.id === message.id);
                if (!currentMessage) return;
                currentMessage.voters = Array.isArray(currentMessage.voters) ? currentMessage.voters : [];
                const voterIndex = currentMessage.voters.indexOf(userKey);
                if (voterIndex >= 0) {
                    currentMessage.voters.splice(voterIndex, 1);
                    currentMessage.upvotes = Math.max(0, (Number(currentMessage.upvotes) || 0) - 1);
                } else {
                    currentMessage.voters.push(userKey);
                    currentMessage.upvotes = (Number(currentMessage.upvotes) || 0) + 1;
                }
                persistClassroomMessages(channel, currentMessages);
                renderClassroomWorkspace();
            });

            tools.append(upvote);
            if (classroomRole() !== "student" || !isReadOnlyChannel(channel)) {
                const replyButton = create("button", "classroom-tool-button");
                replyButton.type = "button";
                replyButton.append(iconFragment("reply"), create("span", "", `Reply · ${(message.replies || []).length}`));
                replyButton.addEventListener("click", () => toggleClassroomReplyForm(channel, message.id, item));
                tools.append(replyButton);
            }

            const canModerate = canPinMessage(channel);
            if (canModerate) {
                const pin = create("button", "classroom-tool-button", message.pinned ? "Unpin" : "Pin");
                pin.type = "button";
                pin.addEventListener("click", () => {
                    if (!canPinMessage(channel)) return;
                    const currentMessages = classroomMessages(channel);
                    const currentMessage = currentMessages.find(candidate => candidate.id === message.id);
                    if (!currentMessage) return;
                    currentMessage.pinned = !currentMessage.pinned;
                    persistClassroomMessages(channel, currentMessages);
                    renderClassroomWorkspace();
                });
                tools.append(pin);
            }
            if (canDeleteMessage(channel, message)) {
                const remove = create(
                    "button",
                    "classroom-tool-button classroom-delete-message",
                    classroomRole() === "admin" ? "Take Down" : "Delete"
                );
                remove.type = "button";
                remove.addEventListener("click", () => openClassroomDeleteDialog({
                    kind: "message",
                    channelId: channel.id,
                    messageId: message.id
                }));
                tools.append(remove);
            }
            item.append(tools);

            const thread = create("div", "classroom-thread");
            const replies = Array.isArray(message.replies) ? message.replies : [];
            if (replies.length) {
                thread.append(create("span", "classroom-thread-heading", `${replies.length} ${replies.length === 1 ? "reply" : "replies"}`));
                replies.forEach(reply => {
                    const row = create("div", "classroom-thread-reply");
                    row.append(
                        profileTrigger(
                            reply.author || "Campus member",
                            reply.role || "Student",
                            String(reply.author || "Campus member"),
                            "profile-name-button"
                        ),
                        create("span", "", String(reply.text || ""))
                    );
                    thread.append(row);
                });
            }
            item.append(thread);
            messageContent.append(item);
        });
        feed.scrollTop = feed.scrollHeight;
    }

    function toggleClassroomReplyForm(channel, messageId, item) {
        if (classroomRole() === "student" && isReadOnlyChannel(channel)) return;
        const existing = $(".classroom-reply-form", item);
        if (existing) {
            existing.remove();
            return;
        }
        const form = create("form", "classroom-reply-form");
        const input = create("input");
        input.maxLength = 500;
        input.placeholder = "Write a reply";
        input.setAttribute("aria-label", "Write a threaded reply");
        const button = create("button", "button button-outline", "Reply");
        button.type = "submit";
        form.append(input, button);
        form.addEventListener("submit", event => {
            event.preventDefault();
            const text = input.value.trim();
            if (!text) return;
            const messages = classroomMessages(channel);
            const message = messages.find(candidate => candidate.id === messageId);
            if (!message) return;
            message.replies = Array.isArray(message.replies) ? message.replies : [];
            message.replies.push({
                id: `reply-${crypto.randomUUID()}`,
                author: currentUser().name,
                role: classroomRoleLabel(currentUser().role),
                createdAt: new Date().toISOString(),
                text
            });
            persistClassroomMessages(channel, messages);
            renderClassroomWorkspace();
        });
        item.querySelector(".classroom-thread").append(form);
        input.focus();
    }

    function openClassroomChannelDialog(subject) {
        if (!canManageSubject(subject.id)) return;
        activeClassroomManageTarget = {kind: "subject-channel", subjectId: subject.id};
        $("#classroom-channel-subject").textContent = subject.name;
        $("#classroom-channel-form").reset();
        $("#classroom-channel-error").textContent = "";
        showModal("classroom-channel-modal");
        $("#classroom-channel-name").focus();
    }

    function openClassroomEditDialog(channel) {
        if (!canManageClassroomChannel(channel)) return;
        activeClassroomManageTarget = {
            kind: channel.isGroup ? "group" : "subject-channel",
            id: channel.id,
            subjectId: channel.subjectId
        };
        $("#classroom-manage-title").textContent = channel.isGroup ? "Edit study group" : "Edit subject channel";
        $("#classroom-manage-kind").textContent = channel.isGroup ? "STUDENT GROUP" : "SUBJECT CHANNEL";
        $("#classroom-manage-name").value = channel.name || "";
        $("#classroom-manage-topic").value = channel.topic || "";
        $("#classroom-manage-error").textContent = "";
        showModal("classroom-manage-modal");
        $("#classroom-manage-name").focus();
    }

    function openClassroomDeleteDialog(target) {
        if (target.kind === "message") {
            const channel = classroomChannels().find(item => item.id === target.channelId);
            const message = channel && classroomMessages(channel).find(item => item.id === target.messageId);
            if (!channel || !message || !canDeleteMessage(channel, message)) return;
        } else if (target.kind === "channel" && !canManageClassroomChannel(target.channel)) {
            return;
        }
        activeClassroomManageTarget = target;
        const isAdminTakeDown = target.kind === "message" && classroomRole() === "admin";
        const message = target.kind === "message"
            ? (isAdminTakeDown ? "Take down this message and its replies?" : "Delete this message and its replies?")
            : `Delete #${target.channel.name} from this university workspace?`;
        $("#classroom-confirm-title").textContent = isAdminTakeDown ? "Take down this message?" : "Confirm action";
        $("#classroom-confirm-delete").textContent = isAdminTakeDown ? "Take Down" : "Delete";
        $("#classroom-confirm-message").textContent = message;
        showModal("classroom-confirm-modal");
    }

    function normalizeClassroomName(value) {
        return String(value || "")
            .trim()
            .replace(/^#+/, "")
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "-")
            .replace(/^-+|-+$/g, "");
    }

    async function saveClassroomChannelEdit(target, name, topic) {
        const channel = classroomChannels().find(item => item.id === target.id);
        if (!channel || !canManageClassroomChannel(channel)) return;
        if (target.kind === "subject-channel") {
            const response = await apiFetch(`/api/classroom/channels/${encodeURIComponent(channel.id)}`, {
                method: "PUT",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({name, topic})
            });
            await readApiResponse(response, "Could not update this subject channel.");
        }
        const localCollection = target.kind === "group"
            ? classroomState.groups
            : classroomState.subjectChannels[target.subjectId] || [];
        const localChannel = localCollection.find(channel => channel.id === target.id);
        const changes = {name, topic};
        if (localChannel) {
            Object.assign(localChannel, changes);
        } else if (target.kind !== "subject-channel") {
            classroomState.channelOverrides[target.id] = {
                ...(classroomState.channelOverrides[target.id] || {}),
                ...changes
            };
        }
        if (target.kind === "subject-channel") {
            serverChannels = serverChannels.map(item => item.id === target.id ? {...item, ...changes} : item);
        }
        persistClassroom();
        closeModal();
        renderClassroomWorkspace();
    }

    async function deleteClassroomTarget(target) {
        if (target.kind === "message") {
            const channel = classroomChannels().find(item => item.id === target.channelId);
            if (!channel) return;
            const messages = classroomMessages(channel);
            const messageIndex = messages.findIndex(message => message.id === target.messageId);
            if (messageIndex < 0) return;
            const message = messages[messageIndex];
            if (!canDeleteMessage(channel, message)) return;
            try {
                await deleteSocialItem("message", message.id);
            } catch (error) {
                window.alert(error.message || "Could not remove this message.");
                return;
            }
            deletedSocialItems.add(`message:${channel.id}:${message.id}`);
            messages.splice(messageIndex, 1);
            persistClassroomMessages(channel, messages);
        } else {
            const channel = target.channel;
            if (!channel || !canManageClassroomChannel(channel)) return;
            if (!channel.isGroup) {
                try {
                    const response = await apiFetch(`/api/classroom/channels/${encodeURIComponent(channel.id)}`, {
                        method: "DELETE"
                    });
                    await readApiResponse(response, "Could not delete this subject channel.");
                } catch (error) {
                    window.alert(error.message || "Could not delete this subject channel.");
                    return;
                }
            }
            if (!channel.isGroup && channel.subjectId && classroomState.subjectChannels[channel.subjectId]) {
                classroomState.subjectChannels[channel.subjectId] =
                    classroomState.subjectChannels[channel.subjectId].filter(item => item.id !== channel.id);
            }
            if (!classroomState.deletedChannels.includes(channel.id)) {
                classroomState.deletedChannels.push(channel.id);
            }
            delete classroomState.channelOverrides[channel.id];
            delete classroomState.messages[channel.id];
            delete classroomState.unreadCounts[channel.id];
            if (activeClassroomChannelId === channel.id) activeClassroomChannelId = null;
            persistClassroom();
        }
        closeModal();
        renderClassroomWorkspace();
    }

    function renderClassroomDrawer(channel) {
        const messages = classroomMessages(channel);
        const pinned = messages.filter(message => message.pinned);
        const pinnedList = $("#classroom-pinned-list");
        pinnedList.replaceChildren();
        if (!pinned.length) {
            pinnedList.append(create("p", "classroom-muted", "No pinned announcements in this channel."));
        } else {
            pinned.forEach(message => {
                const item = create("div", "classroom-pinned-item");
                item.append(
                    profileTrigger(
                        message.author || "Campus member",
                        message.role || "Student",
                        String(message.author || "Campus member"),
                        "profile-name-button"
                    ),
                    create("span", "", String(message.text || ""))
                );
                pinnedList.append(item);
            });
        }

        const memberList = $("#classroom-member-list");
        memberList.replaceChildren();
        renderGroupInviteActions(channel);
        const members = channel.members || (data.classroom && data.classroom.members) || [];
        members.forEach(member => {
            const row = create("div", "classroom-member");
            row.append(profileTrigger(member.name, member.role, initials(member.name), "classroom-message-avatar profile-trigger"));
            const copy = create("span", "classroom-member-copy");
            copy.append(
                profileTrigger(member.name, member.role, member.name, "profile-name-button"),
                create("span", "", member.role)
            );
            row.append(copy);
            memberList.append(row);
        });
        const currentUser = window.CAMPUSAID_USER;
        if (!members.some(member => member.name === currentUser.name)) {
            const row = create("div", "classroom-member");
            row.append(profileTrigger(currentUser.name, currentUser.role, initials(currentUser.name), "classroom-message-avatar profile-trigger"));
            const copy = create("span", "classroom-member-copy");
            copy.append(
                profileTrigger(currentUser.name, currentUser.role, currentUser.name, "profile-name-button"),
                create("span", "", classroomRoleLabel(currentUser.role))
            );
            row.append(copy);
            memberList.prepend(row);
        }

        const banner = $("#classroom-pinned-banner");
        banner.replaceChildren();
        banner.classList.toggle("hidden", !pinned.length);
        if (pinned.length) {
            banner.append(create("strong", "", "Pinned · "), create("span", "", String(pinned[pinned.length - 1].text || "")));
        }

        function renderGroupInviteActions(channel) {
            const actions = $("#classroom-group-invite-actions");
            if (!actions) return;
            actions.replaceChildren();
            if (!channel.isGroup || channel.visibility !== "private") return;
            const group = serverGroups.find(item => item.id === channel.id);
            if (!group || !privateGroupAccessible(group)) return;
            const copy = create("button", "button button-outline", "Copy Invite Code");
            copy.type = "button";
            copy.addEventListener("click", async () => {
                try {
                    if (!navigator.clipboard || !navigator.clipboard.writeText) {
                        throw new Error("Clipboard access is unavailable in this browser.");
                    }
                    await navigator.clipboard.writeText(group.inviteCode);
                    copy.textContent = "Invite Code Copied";
                } catch (error) {
                    window.alert(error.message || "Could not copy the invite code.");
                }
            });
            actions.append(copy);
            if (group.creator === currentUser().name) {
                const regenerate = create("button", "button button-outline", "Regenerate Code");
                regenerate.type = "button";
                regenerate.addEventListener("click", async () => {
                    if (!window.confirm("Regenerate this private group's invite code? The current code will stop working.")) return;
                    try {
                        const response = await apiFetch(`/api/classroom/groups/${encodeURIComponent(group.id)}/invite`, {
                            method: "POST"
                        });
                        const result = await readApiResponse(response, "Could not regenerate the invite code.");
                        serverGroups = serverGroups.map(item => item.id === group.id
                            ? {...item, inviteCode: result.inviteCode}
                            : item);
                        renderClassroomDrawer({...channel, inviteCode: result.inviteCode});
                    } catch (error) {
                        window.alert(error.message || "Could not regenerate the invite code.");
                    }
                });
                actions.append(regenerate);
            }
        }
    }

    function renderClassroomAttachmentPreview() {
        const preview = $("#classroom-attachment-preview");
        preview.replaceChildren();
        preview.classList.toggle("hidden", !pendingClassroomAttachment);
        if (!pendingClassroomAttachment) return;
        preview.append(iconFragment("file"), create("span", "", `${pendingClassroomAttachment.name} · sample preview`));
        const remove = create("button", "", "Remove");
        remove.type = "button";
        remove.addEventListener("click", () => {
            pendingClassroomAttachment = null;
            renderClassroomAttachmentPreview();
        });
        preview.append(remove);
    }

    function renderFees(feed) {
        const panel = create("section", "card route-card");
        panel.append(create("p", "eyebrow", "STUDENT FINANCE"), create("h2", "", "Fee Portal"));
        panel.append(create("p", "route-intro", "This demo connects fee guidance to your university's published policy. For payments or account-specific support, contact your institution directly."));
        const feePolicy = college.policies && (college.policies.fee || college.policies.fee_policy);
        if (feePolicy && Array.isArray(feePolicy.rules)) {
            feePolicy.rules.forEach(rule => panel.append(create("div", "policy-rule", rule)));
        } else {
            panel.append(create("div", "empty-state", "Ask CampusAid for institution-specific fee guidance."));
        }
        const button = create("button", "button button-outline", "Ask CampusAid about fees");
        button.type = "button";
        button.addEventListener("click", () => {
            openAssistant();
            $("#assistant-input").value = "Can you explain my university's fee policy?";
            $("#assistant-input").focus();
        });
        panel.append(button);
        feed.append(panel);
    }

    function renderFeedHeading() {
        const titles = {feed: "Campus Feed", academics: "Academics", classroom: "Classroom", messages: "Direct Messages", fees: "Fee Portal", notices: "University Notices", policy: "Policy Manager"};
        const classroomActive = activeView === "classroom";
        const messagesActive = activeView === "messages";
        const policyActive = activeView === "policy" && classroomRole() === "admin";
        $("#feed-title").textContent = titles[activeView] || "Campus Feed";
        $("#feed-eyebrow").textContent = activeView === "feed" ? (scope === "campus" ? "YOUR CAMPUS, CONNECTED" : "UNIVERSITY COMMUNITY") : "YOUR UNIVERSITY WORKSPACE";
        $("#main-content").classList.toggle("classroom-mode", classroomActive);
        $("#main-content").classList.toggle("dm-mode", messagesActive);
        $("#main-content").classList.toggle("policy-mode", policyActive);
        $("#classroom-workspace").classList.toggle("hidden", !classroomActive);
        $("#direct-messages-workspace").classList.toggle("hidden", !messagesActive);
        const policyWorkspace = $("#policy-manager-workspace");
        if (policyWorkspace) policyWorkspace.classList.toggle("hidden", !policyActive);
        $(".discovery-column").classList.toggle("hidden", classroomActive || messagesActive || policyActive);
        $(".utility-rail").classList.toggle("hidden", classroomActive || messagesActive || policyActive);
        $("#category-filters").classList.toggle("hidden", activeView !== "feed");
        $("#composer").classList.toggle("hidden", activeView !== "feed");
        $("#compose-focus").classList.toggle("hidden", activeView !== "feed");
        $("#stories-tray").closest(".stories-panel").classList.toggle("hidden", activeView !== "feed");
    }

    function updateActiveNavigation() {
        $$(".nav-link[data-view]").forEach(link => link.classList.toggle("active", link.dataset.view === activeView));
    }

    function renderRail() {
        const deadlineList = $("#deadlines-list");
        deadlineList.replaceChildren();
        data.deadlines.slice(0, 3).forEach(item => deadlineList.append(renderDeadline(item)));

        const driveList = $("#drives-list");
        driveList.replaceChildren();
        data.drives.slice(0, 2).forEach(drive => {
            const item = create("div", "drive-item");
            item.append(create("span", "drive-mark", initials(drive.company)));
            const copy = create("span", "drive-copy");
            copy.append(create("strong", "", drive.role), create("small", "", `${drive.company} · ${drive.location}`));
            item.append(copy);
            driveList.append(item);
        });

        const clubsList = $("#clubs-list");
        clubsList.replaceChildren();
        data.clubs.slice(0, 3).forEach(club => {
            const item = create("div", "club-item");
            item.append(create("span", "club-avatar", club.initials || initials(club.name)));
            const copy = create("span", "club-copy");
            copy.append(create("strong", "", club.name), create("small", "", club.members));
            const joined = state.joined.includes(club.id);
            const button = create("button", `club-join${joined ? " joined" : ""}`, joined ? "Joined" : "Join");
            button.type = "button";
            button.setAttribute("aria-pressed", String(joined));
            button.addEventListener("click", () => {
                state.joined = joined ? state.joined.filter(id => id !== club.id) : [...state.joined, club.id];
                persist();
                renderRail();
            });
            item.append(copy, button);
            clubsList.append(item);
        });
    }

    function updateScope(nextScope) {
        scope = nextScope;
        $$(".feed-switch-button").forEach(button => button.classList.toggle("active", button.dataset.scope === scope));
        renderStories();
        renderFeed();
        renderFeedHeading();
    }

    function showModal(id) {
        $$(".dialog").forEach(dialog => dialog.classList.add("hidden"));
        $(`#${id}`).classList.remove("hidden");
        $("#modal-overlay").classList.remove("hidden");
        const close = $(`#${id} [data-close-dialog]`);
        if (close) close.focus();
    }

    function closeModal() {
        if (storyTimer) window.clearTimeout(storyTimer);
        storyTimer = null;
        $("#modal-overlay").classList.add("hidden");
        $$(".dialog").forEach(dialog => dialog.classList.add("hidden"));
    }

    async function sharePost(post) {
        const shareText = `${post.author} on ${post.university}: ${post.text}`;
        try {
            await navigator.clipboard.writeText(shareText);
            $("#feed-eyebrow").textContent = "POST LINK COPIED";
            window.setTimeout(renderFeedHeading, 1800);
        } catch (_error) {
            window.prompt("Copy this post:", shareText);
        }
    }

    function renderSaved() {
        const list = $("#saved-content");
        list.replaceChildren();
        const posts = getAllPosts().filter(post => state.saved.includes(post.id));
        if (!posts.length) {
            list.append(create("div", "empty-state", "Posts you save will be collected here."));
            return;
        }
        posts.forEach(post => {
            const item = create("div", "notice-row");
            item.append(create("strong", "", `${post.author} · ${post.category}`), create("p", "", post.text));
            list.append(item);
        });
    }

    function renderNotifications() {
        $("#notifications-title").textContent = "Notifications";
        const list = $("#notifications-content");
        list.replaceChildren();
        if (preferences.reminders) {
            data.deadlines.slice(0, 3).forEach(deadline => {
                const item = create("div", "notice-row");
                item.append(create("strong", "", deadline.title), create("p", "", `${deadline.date} ${deadline.month} · ${deadline.detail}`));
                list.append(item);
            });
        }
        if (preferences.announcements) {
            scopedPosts().slice(0, 2).forEach(post => {
                const item = create("div", "notice-row");
                item.append(create("strong", "", post.category), create("p", "", `${post.author} · ${post.text}`));
                list.append(item);
            });
        }
        if (!list.children.length) list.append(create("p", "muted-copy", "Notifications are turned off in Settings."));
    }

    function savePreferences() {
        preferences.announcements = $("#pref-announcements").checked;
        preferences.reminders = $("#pref-reminders").checked;
        localStorage.setItem(preferencesKey, JSON.stringify(preferences));
        if (!$("#notifications-modal").classList.contains("hidden")) renderNotifications();
    }

    function renderView() {
        renderFeedHeading();
        updateActiveNavigation();
        if (activeView === "policy") return;
        renderFeed();
    }

    async function switchDemoUser(role) {
        try {
            const response = await apiFetch("/auth/switch-demo-user", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({role})
            });
            const result = await readApiResponse(response, "Could not switch demo identity.");
            window.CAMPUSAID_USER = result.user;
            await loadServerState();
            renderProfile();
            renderView();
        } catch (error) {
            $("#demo-user-switch").value = currentUser().role;
            window.alert(error.message);
        }
    }

    async function logout() {
        try {
            const response = await apiFetch("/logout", {method: "POST"});
            const result = await readApiResponse(response, "Unable to log out.");
            window.location.assign(result.redirect);
        } catch (error) {
            window.alert(error.message);
        }
    }

    function closeAccountDropdown() {
        $("#profile-dropdown").classList.add("hidden");
        $("#profile-button").setAttribute("aria-expanded", "false");
    }

    function toggleAccountDropdown() {
        const dropdown = $("#profile-dropdown");
        const isOpen = dropdown.classList.toggle("hidden") === false;
        $("#profile-button").setAttribute("aria-expanded", String(isOpen));
    }

    function assistantSave() {
        localStorage.setItem(assistantKey, JSON.stringify(assistant));
    }

    function appendAssistantMessage(role, text) {
        const node = create("div", `assistant-message${role === "user" ? " user" : ""}`, text);
        $("#assistant-messages").append(node);
        $("#assistant-messages").scrollTop = $("#assistant-messages").scrollHeight;
        return node;
    }

    function renderAssistant() {
        const messages = $("#assistant-messages");
        messages.replaceChildren();
        if (!assistant.messages.length) {
            appendAssistantMessage("assistant", `Hi ${currentUser().name.split(" ")[0]}. What can I help with at ${college.name}?`);
            const suggestions = college.id === "abc_college"
                ? [
                    "What is the minimum attendance requirement?",
                    "How do I apply for fee installments?",
                    "What are the hostel curfew rules?",
                    "Draft a medical leave application"
                ]
                : [
                    "What is the minimum attendance requirement?",
                    "How can I request a fee installment?",
                    "What are the hostel rules?",
                    "Draft a medical leave application"
                ];
            const suggestionList = create("div", "assistant-suggestions");
            suggestions.forEach(suggestion => {
                const button = create("button", "suggestion-bubble", suggestion);
                button.type = "button";
                button.addEventListener("click", () => sendAssistantMessage(suggestion));
                suggestionList.append(button);
            });
            messages.append(suggestionList);
        } else {
            assistant.messages.forEach(message => appendAssistantMessage(message.role, message.content));
        }
        $("#assistant-document").classList.toggle("hidden", !assistant.document);
        if (assistant.document) $("#assistant-document-name").textContent = assistant.document.name;
    }

    function openAssistant() {
        $("#assistant-drawer").classList.add("open");
        $("#assistant-drawer").setAttribute("aria-hidden", "false");
        $("#campusaid-launcher").classList.add("hidden");
        renderAssistant();
        $("#assistant-input").focus();
    }

    function closeAssistant() {
        $("#assistant-drawer").classList.remove("open");
        $("#assistant-drawer").setAttribute("aria-hidden", "true");
        $("#campusaid-launcher").classList.remove("hidden");
    }

    async function sendAssistantMessage(text) {
        const message = text.trim();
        if (!message) return;
        const suggestions = $("#assistant-messages").querySelector(".assistant-suggestions");
        if (suggestions) suggestions.remove();
        const previousMessages = assistant.messages.slice();
        appendAssistantMessage("user", message);
        assistant.messages.push({role: "user", content: message});
        assistantSave();
        $("#assistant-input").value = "";
        $("#assistant-send").disabled = true;

        try {
            if (previousMessages.length === 0) {
                assistant.title = message.slice(0, 40);
                assistantSave();
            }
            const response = await apiFetch("/chat", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    message,
                    history: previousMessages.filter(item => ["user", "assistant"].includes(item.role)),
                    document_text: assistant.document ? assistant.document.content : "",
                    document_name: assistant.document ? assistant.document.name : "",
                    college_id: college.id
                })
            });
            const result = await readApiResponse(response, "CampusAid couldn't respond just now. Please try again.");
            if (typeof result.reply !== "string" || !result.reply.trim()) {
                throw new Error("CampusAid couldn't respond just now. Please try again.");
            }
            assistant.messages.push({role: "assistant", content: result.reply});
            assistantSave();
            appendAssistantMessage("assistant", assistant.messages[assistant.messages.length - 1].content);
            if (previousMessages.length === 0) {
                apiFetch("/generate_title", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({message})
                })
                    .then(titleResponse => readApiResponse(titleResponse, "CampusAid could not generate a chat title."))
                    .then(titleData => {
                        assistant.title = titleData.title || message.slice(0, 40);
                        assistantSave();
                    })
                    .catch(error => console.error("Chat title generation failed:", error));
            }
        } catch (error) {
            const errorMessage = error instanceof TypeError
                ? "CampusAid couldn't reach its AI service just now. Please try again."
                : (error.message || "CampusAid couldn't respond just now. Please try again.");
            assistant.messages.push({role: "notice", content: errorMessage});
            assistantSave();
            appendAssistantMessage("assistant", errorMessage);
        } finally {
            $("#assistant-send").disabled = false;
            $("#assistant-input").focus();
        }
    }

    async function uploadAssistantDocument(file) {
        if (!file) return;
        if (file.size > 10 * 1024 * 1024) {
            appendAssistantMessage("assistant", "This PDF is larger than the 10 MB upload limit.");
            return;
        }
        const formData = new FormData();
        formData.append("file", file);
        $("#assistant-document-name").textContent = "Reading document...";
        $("#assistant-document").classList.remove("hidden");
        try {
            const response = await apiFetch("/upload", {method: "POST", body: formData});
            const result = await readApiResponse(response, "Could not read the PDF.");
            if (result.status !== "success") throw new Error(result.message || "Could not read the PDF.");
            assistant.document = {name: result.filename, content: String(result.content || "").slice(0, 8000)};
            assistantSave();
            $("#assistant-document-name").textContent = assistant.document.name;
            appendAssistantMessage("assistant", result.message);
        } catch (error) {
            $("#assistant-document").classList.toggle("hidden", !assistant.document);
            appendAssistantMessage("assistant", error.message || "Could not read the PDF.");
        } finally {
            $("#assistant-file").value = "";
        }
    }

    async function resetAssistant() {
        try {
            const response = await apiFetch("/reset", {method: "POST"});
            await readApiResponse(response, "Could not start a new chat.");
            assistant = {messages: [], document: null, title: "New Chat"};
            assistantSave();
            renderAssistant();
        } catch (error) {
            appendAssistantMessage("assistant", error.message || "Could not start a new chat.");
        }
    }

    function bindEvents() {
        const themeButton = $("#theme-toggle");
        if (themeButton) themeButton.addEventListener("click", () => setTheme(document.documentElement.classList.contains("dark") ? "light" : "dark"));
        const settingsThemeButton = $("#settings-theme-toggle");
        if (settingsThemeButton) settingsThemeButton.addEventListener("click", () => setTheme(document.documentElement.classList.contains("dark") ? "light" : "dark"));
        $("#pref-announcements").checked = preferences.announcements;
        $("#pref-reminders").checked = preferences.reminders;
        $("#pref-announcements").addEventListener("change", savePreferences);
        $("#pref-reminders").addEventListener("change", savePreferences);
        const sidebarToggle = $("#sidebar-toggle");
        if (sidebarToggle) sidebarToggle.addEventListener("click", () => {
            $("#workspace").classList.toggle("sidebar-collapsed");
            const collapsed = $("#workspace").classList.contains("sidebar-collapsed");
            localStorage.setItem("campusaid_sidebar", collapsed ? "collapsed" : "expanded");
            sidebarToggle.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
            sidebarToggle.title = collapsed ? "Expand sidebar" : "Collapse sidebar";
        });
        $$(".feed-switch-button").forEach(button => button.addEventListener("click", () => updateScope(button.dataset.scope)));
        $$(".nav-link[data-view]").forEach(button => button.addEventListener("click", () => {
            activeView = button.dataset.view;
            activeCategory = "All Posts";
            renderFilters();
            renderView();
        }));
        $("#classroom-open-channels").addEventListener("click", () => $("#classroom-shell").classList.add("channels-open"));
        $("#classroom-mobile-channels").addEventListener("click", () => $("#classroom-shell").classList.remove("channels-open"));
        $("#classroom-toggle-members").addEventListener("click", () => {
            if (window.matchMedia("(max-width: 1100px)").matches) {
                $("#classroom-shell").classList.toggle("members-open");
            } else {
                $("#classroom-shell").classList.toggle("drawer-hidden");
            }
        });
        $("#classroom-attach").addEventListener("click", () => {
            pendingClassroomAttachment = pendingClassroomAttachment
                ? null
                : {name: "lecture-notes.pdf", type: "PDF note"};
            renderClassroomAttachmentPreview();
        });
        $("#classroom-message-input").addEventListener("keydown", event => {
            if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                $("#classroom-composer").requestSubmit();
            }
        });
        $("#classroom-composer").addEventListener("submit", async event => {
            event.preventDefault();
            $("#classroom-message-error").textContent = "";
            const channel = classroomChannels().find(item => item.id === activeClassroomChannelId);
            const text = $("#classroom-message-input").value.trim();
            if (!channel || (!text && !pendingClassroomAttachment)) return;
            if (classroomRole() === "student" && isReadOnlyChannel(channel)) return;
            const messages = classroomMessages(channel);
            const message = {
                id: `message-${crypto.randomUUID()}`,
                author: currentUser().name,
                role: currentUser().role,
                createdAt: new Date().toISOString(),
                text,
                attachment: pendingClassroomAttachment ? {...pendingClassroomAttachment} : null,
                upvotes: 0,
                voters: [],
                replies: []
            };
            try {
                await registerSocialItem("message", message.id, channel.id);
            } catch (error) {
                $("#classroom-message-error").textContent = error.message || "Could not send this message.";
                return;
            }
            messages.push(message);
            persistClassroomMessages(channel, messages);
            classroomState.unreadCounts[channel.id] = 0;
            pendingClassroomAttachment = null;
            $("#classroom-message-input").value = "";
            renderClassroomWorkspace();
            $("#classroom-message-input").focus();
        });
        $("#classroom-group-form").addEventListener("submit", async event => {
            event.preventDefault();
            const error = $("#classroom-group-error");
            const name = normalizeClassroomName($("#classroom-group-name").value);
            const duplicate = classroomChannels().some(channel => channel.name.toLowerCase() === name);
            if (!name || duplicate) {
                error.textContent = duplicate
                    ? "A group with that name already exists at this university."
                    : "Enter a group name using letters or numbers.";
                return;
            }
            try {
                const response = await apiFetch("/api/classroom/groups", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({
                        name,
                        topic: $("#classroom-group-topic").value.trim(),
                        visibility: $("#classroom-group-visibility").value
                    })
                });
                const result = await readApiResponse(response, "Could not create this group.");
                serverGroups = serverGroups.filter(group => group.id !== result.group.id).concat(result.group);
                activeClassroomChannelId = result.group.id;
                $("#classroom-group-form").reset();
                error.textContent = "";
                closeModal();
                renderView();
            } catch (requestError) {
                error.textContent = requestError.message || "Could not create this group.";
            }
        });
        const joinGroupForm = $("#classroom-join-form");
        if (joinGroupForm) joinGroupForm.addEventListener("submit", async event => {
            event.preventDefault();
            const error = $("#classroom-join-error");
            error.textContent = "";
            const inviteCode = $("#classroom-join-code").value.trim();
            try {
                const response = await apiFetch("/api/classroom/groups/join", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({inviteCode})
                });
                const result = await readApiResponse(response, "Could not join this private group.");
                serverGroups = serverGroups.filter(group => group.id !== result.group.id).concat(result.group);
                activeClassroomChannelId = result.group.id;
                $("#classroom-join-code").value = "";
                closeModal();
                renderView();
            } catch (requestError) {
                error.textContent = requestError.message || "Could not join this private group.";
            }
        });
        $("#classroom-channel-form").addEventListener("submit", async event => {
            event.preventDefault();
            const error = $("#classroom-channel-error");
            const subject = classroomSubjects().find(item => item.id === activeClassroomManageTarget?.subjectId);
            const name = normalizeClassroomName($("#classroom-channel-name").value);
            if (!subject || !canManageSubject(subject.id) || !name) {
                error.textContent = "You do not have permission to create a channel here, or the channel name is invalid.";
                return;
            }
            if (classroomChannels().some(channel => channel.name.toLowerCase() === name)) {
                error.textContent = "A channel with that name already exists at this university.";
                return;
            }
            const channel = {
                id: `channel-${crypto.randomUUID()}`,
                name,
                topic: $("#classroom-channel-topic-input").value.trim() || "Subject discussion.",
                type: $("#classroom-channel-type").value,
                unread: 0,
                messages: [],
                isCustom: true
            };
            try {
                const response = await apiFetch("/api/classroom/channels", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({...channel, subjectId: subject.id})
                });
                await readApiResponse(response, "Could not create this subject channel.");
            } catch (requestError) {
                error.textContent = requestError.message || "Could not create this subject channel.";
                return;
            }
            serverChannels.push({...channel, subjectId: subject.id});
            classroomState.expandedSubjects[subject.id] = true;
            persistClassroom();
            activeClassroomChannelId = channel.id;
            closeModal();
            renderClassroomWorkspace();
        });
        $("#classroom-manage-form").addEventListener("submit", async event => {
            event.preventDefault();
            const target = activeClassroomManageTarget;
            const error = $("#classroom-manage-error");
            if (!target || !["group", "subject-channel"].includes(target.kind)) return;
            const channel = classroomChannels().find(item => item.id === target.id);
            if (!channel || !canManageClassroomChannel(channel)) return;
            const name = normalizeClassroomName($("#classroom-manage-name").value);
            const topic = $("#classroom-manage-topic").value.trim();
            if (!name) {
                error.textContent = "Enter a channel name using letters or numbers.";
                return;
            }
            if (classroomChannels().some(item => item.id !== channel.id && item.name.toLowerCase() === name)) {
                error.textContent = "A channel with that name already exists at this university.";
                return;
            }
            try {
                await saveClassroomChannelEdit(target, name, topic || "Discussion for this channel.");
            } catch (requestError) {
                error.textContent = requestError.message || "Could not update this subject channel.";
            }
        });
        $("#classroom-confirm-delete").addEventListener("click", async () => {
            const target = activeClassroomManageTarget;
            if (!target) return;
            if (target.kind === "message") {
                const channel = classroomChannels().find(item => item.id === target.channelId);
                const message = channel && classroomMessages(channel).find(item => item.id === target.messageId);
                if (!channel || !message || !canDeleteMessage(channel, message)) return;
            } else if (target.kind === "channel") {
                const channel = target.channel;
                if (!channel || !canManageClassroomChannel(channel)) return;
            } else {
                return;
            }
            await deleteClassroomTarget(target);
        });
        $("#post-confirm-delete").addEventListener("click", async () => {
            const post = activePostManageTarget;
            if (!post || !canDeletePost(post)) return;
            try {
                await deleteSocialItem("post", post.id);
            } catch (error) {
                window.alert(error.message || "Could not remove this post.");
                return;
            }
            deletedSocialItems.add(`post:${post.id}`);
            state.deletedPosts = [...new Set([...state.deletedPosts, post.id])];
            state.pinnedPosts = state.pinnedPosts.filter(id => id !== post.id);
            activePostManageTarget = null;
            persist();
            closeModal();
            renderFeed();
        });
        document.addEventListener("click", event => {
            if (!event.target.closest(".post-menu")) {
                $$(".post-menu-dropdown").forEach(menu => menu.classList.add("hidden"));
                $$(".post-more").forEach(trigger => trigger.setAttribute("aria-expanded", "false"));
            }
            $$(".classroom-channel-menu").forEach(menu => menu.classList.add("hidden"));
        });
        $("#feed-search").addEventListener("input", renderFeed);
        $("#feed-search").addEventListener("keydown", event => {
            if (event.key === "Escape") event.currentTarget.value = "";
            renderFeed();
        });
        $("#compose-focus").addEventListener("click", () => {
            $("#composer").classList.add("expanded");
            $("#post-content").focus();
        });
        $("#composer-prompt").addEventListener("click", () => {
            $("#composer").classList.add("expanded");
            $("#post-content").focus();
        });
        $("#publish-post").addEventListener("click", async () => {
            const content = $("#post-content").value.trim();
            if (!content) {
                $("#post-content").focus();
                return;
            }
            const post = {
                id: `post-${crypto.randomUUID()}`,
                author: currentUser().name,
                role: currentUser().role,
                collegeId: college.id,
                university: college.name,
                category: $("#post-category").value,
                time: "Just now",
                text: content,
                likes: 0,
                comments: []
            };
            $("#post-error").textContent = "";
            try {
                await registerSocialItem("post", post.id);
            } catch (error) {
                $("#post-error").textContent = error.message || "Could not publish this post.";
                return;
            }
            state.posts.unshift(post);
            $("#post-content").value = "";
            $("#composer").classList.remove("expanded");
            activeView = "feed";
            activeCategory = "All Posts";
            persist();
            renderFilters();
            renderStories();
            renderView();
        });
        const profileButton = $("#profile-button");
        if (profileButton) {
            profileButton.addEventListener("click", event => {
                event.stopPropagation();
                toggleAccountDropdown();
            });
            $("#account-menu-profile").addEventListener("click", () => {
                closeAccountDropdown();
                renderProfile();
                showModal("id-modal");
            });
            $("#account-menu-settings").addEventListener("click", () => {
                closeAccountDropdown();
                showModal("settings-modal");
            });
            $("#account-menu-logout").addEventListener("click", () => {
                closeAccountDropdown();
                logout();
            });
            document.addEventListener("click", event => {
                if (!$("#account-menu").contains(event.target)) closeAccountDropdown();
            });
        }
        const notificationsButton = $("#notifications-button");
        if (notificationsButton) notificationsButton.addEventListener("click", () => {
            renderNotifications();
            showModal("notifications-modal");
        });
        const savedButton = $("#saved-button");
        if (savedButton) savedButton.addEventListener("click", () => {
            renderSaved();
            showModal("saved-modal");
        });
        const helpButton = $("#help-button");
        if (helpButton) helpButton.addEventListener("click", () => showModal("help-modal"));
        $("#story-previous").addEventListener("click", () => {
            if (activeStoryIndex > 0) {
                activeStoryIndex -= 1;
                renderStory();
            }
        });
        $("#story-next").addEventListener("click", () => {
            if (activeStoryIndex < visibleStories.length - 1) {
                activeStoryIndex += 1;
                renderStory();
            } else {
                closeModal();
            }
        });
        $("#modal-overlay").addEventListener("click", event => {
            if (event.target === $("#modal-overlay") || event.target.closest("[data-close-dialog]")) closeModal();
        });
        document.addEventListener("keydown", event => {
            if (event.key === "Escape") {
                closeAccountDropdown();
                closeModal();
            }
            if (event.key === "/" && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) {
                event.preventDefault();
                $("#feed-search").focus();
            }
        });
        $("#profile-follow-button").addEventListener("click", () => {
            if (!activeProfile || activeProfile.isSelf) return;
            const following = socialState.following.includes(activeProfile.id);
            socialState.following = following
                ? socialState.following.filter(id => id !== activeProfile.id)
                : [...socialState.following, activeProfile.id];
            localStorage.setItem(socialStateKey, JSON.stringify(socialState));
            renderUserProfile(profileFor(activeProfile.name, activeProfile.roleValue));
        });
        $("#profile-request-button").addEventListener("click", () => {
            if (!activeProfile || activeProfile.isSelf) return;
            const requested = socialState.requests.includes(activeProfile.id);
            socialState.requests = requested
                ? socialState.requests.filter(id => id !== activeProfile.id)
                : [...socialState.requests, activeProfile.id];
            localStorage.setItem(socialStateKey, JSON.stringify(socialState));
            renderUserProfile(profileFor(activeProfile.name, activeProfile.roleValue));
        });
        $("#profile-message-button").addEventListener("click", () => {
            const profile = activeProfile;
            closeModal();
            startDirectMessage(profile);
        });
        $("#dm-compose-form").addEventListener("submit", event => {
            event.preventDefault();
            const text = $("#dm-message-input").value.trim();
            if (!text) return;
            const conversation = visibleDirectMessageConversations().find(item => item.id === activeDMConversationId);
            if (!conversation || !conversation.participantIds.includes(currentUserId())) return;
            conversation.messages.push({
                id: `dm-message-${crypto.randomUUID()}`,
                senderId: currentUserId(),
                text,
                createdAt: new Date().toISOString()
            });
            persistDirectMessages();
            $("#dm-message-input").value = "";
            renderDirectMessages();
            $("#dm-message-input").focus();
        });
        const demoUserSwitch = $("#demo-user-switch");
        if (demoUserSwitch) demoUserSwitch.addEventListener("change", event => switchDemoUser(event.target.value));
        const resetDemoData = $("#reset-demo-data");
        if (resetDemoData) resetDemoData.addEventListener("click", async () => {
            if (!window.confirm("Reset local demo posts, likes, comments, messages, bookmarks, and CampusAid chat?")) return;
            localStorage.removeItem(stateKey);
            localStorage.removeItem(assistantKey);
            localStorage.removeItem(classroomStateKey);
            localStorage.removeItem(directMessagesKey);
            localStorage.removeItem(viewedStoriesKey);
            localStorage.removeItem(socialStateKey);
            localStorage.removeItem("campusaid_chats");
            viewedStories.clear();
            state.posts = [];
            state.liked = {};
            state.saved = [];
            state.joined = [];
            state.comments = {};
            state.deletedPosts = [];
            state.pinnedPosts = [];
            assistant = {messages: [], document: null, title: "New Chat"};
            classroomState.groups = [];
            classroomState.messages = {};
            socialState.following = [];
            socialState.requests = [];
            directMessageConversations = [];
            activeDMConversationId = null;
            classroomState.unreadCounts = {};
            classroomState.expandedSubjects = {};
            activeClassroomChannelId = null;
            await resetAssistant();
            renderRail();
            renderFeed();
            renderStories();
            renderSaved();
            renderProfile();
        });
        $$(".help-option").forEach(button => button.addEventListener("click", () => {
            const target = button.dataset.help;
            closeModal();
            if (target === "campusaid") {
                openAssistant();
            } else {
                activeView = target === "fees" ? "fees" : "academics";
                renderView();
            }
        }));
        $$(".utility-link").forEach(button => button.addEventListener("click", () => {
            activeView = button.dataset.viewLink;
            activeCategory = button.dataset.category || "All Posts";
            renderFilters();
            renderView();
            window.scrollTo({top: 0, behavior: "smooth"});
        }));
        $("#campusaid-launcher").addEventListener("click", openAssistant);
        $("#assistant-close").addEventListener("click", closeAssistant);
        $("#assistant-reset").addEventListener("click", resetAssistant);
        $("#assistant-form").addEventListener("submit", event => {
            event.preventDefault();
            sendAssistantMessage($("#assistant-input").value);
        });
        $("#assistant-upload").addEventListener("click", () => $("#assistant-file").click());
        $("#assistant-file").addEventListener("change", event => uploadAssistantDocument(event.target.files[0]));
        $("#assistant-remove-document").addEventListener("click", () => {
            assistant.document = null;
            assistantSave();
            $("#assistant-document").classList.add("hidden");
        });
    }

    async function init() {
        try {
            const response = await fetch("/static/data/mockData.json");
            if (!response.ok) throw new Error("Could not load campus demo content.");
            const mockData = await response.json();
            data = mockData.colleges[college.id];
            if (!data) throw new Error("No demo content is configured for this university.");
        } catch (error) {
            data = {stories: [], posts: [], deadlines: [], drives: [], clubs: []};
            $("#feed-list").append(create("div", "empty-state card", error.message));
        }

        await loadServerState();
        if (localStorage.getItem("campusaid_theme") === "dark") document.documentElement.classList.add("dark");
        const sidebarToggle = $("#sidebar-toggle");
        if (sidebarToggle) {
            const collapsedSidebar = window.matchMedia("(max-width: 820px)").matches || localStorage.getItem("campusaid_sidebar") === "collapsed";
            if (collapsedSidebar) $("#workspace").classList.add("sidebar-collapsed");
            sidebarToggle.setAttribute("aria-label", collapsedSidebar ? "Expand sidebar" : "Collapse sidebar");
            sidebarToggle.title = collapsedSidebar ? "Expand sidebar" : "Collapse sidebar";
        }
        renderProfile();
        renderThemeButtons();
        renderStories();
        renderFilters();
        renderRail();
        bindEvents();
        renderView();
        initialized = true;
        renderAssistant();
    }

    document.addEventListener("DOMContentLoaded", init);
})();
