# CampusAid

> An emotionally intelligent AI companion for college students — with a smart onboarding platform that makes it easy for any institution to deploy.

CampusAid is an AI-powered chatbot that helps college students navigate policies, deadlines, mental health struggles, and everyday college life. Unlike generic chatbots, it understands each college's specific rules and responds with genuine empathy — from casual questions to crisis moments.

---

## Why CampusAid?

Every college student has been here:

- It's 2 AM. Exam tomorrow. Missed the last internal test. Panicking.
- Financial trouble. Can't tell parents. Don't know if fee deferral is even an option.
- Overwhelmed. Feel like quitting. No one to talk to.

Existing solutions fail:

- **Email admin?** Days for a reply.
- **Google?** Generic advice, not your college.
- **ChatGPT?** Doesn't know your specific policies.
- **Friends?** Might be sleeping. Or don't know either.

**CampusAid is the missing layer** — an AI that knows YOUR college, understands YOUR emotions, and helps YOU take the next step.

---

## Key Features

### Emotionally Intelligent AI

- Detects 6 emotional states: casual, confused, stressed, frustrated, distressed, crisis
- Adjusts tone and response style based on detected emotion
- Empathetic first-aid before information dumps
- Automatic crisis escalation with helpline numbers (iCall, Vandrevala Foundation)

### Multi-College Support

- Each college gets an isolated instance with its own policies
- College JSON files seed a local SQLite database on first startup
- Live policy edits and audit events persist in `campusaid.db`
- Adding a college JSON file seeds that college without replacing existing database data

### Smart Onboarding (Centerpiece Feature)

- Admins drag-and-drop PDF/DOCX handbooks
- AI extracts every policy automatically
- Auto-categorization (academic, financial, administrative, emotional)
- Live progress streaming during extraction
- Review and approve with one click
- Smart duplicate detection
- Listed policies refresh CampusAid's college-specific prompt immediately

### Classroom Collaboration

- College-scoped subject channels and student groups
- Role-aware channel creation, group management, announcements, and moderation
- Discussion messages, replies, pinned posts, and channel changes persist in browser local storage

### Document Q&A for Students

- Students upload their own study materials (PDFs)
- Ask questions about their assignments, notes, syllabi
- AI answers using the uploaded document as primary context

### Bilingual Support

- Auto-detects Hindi, English, and Hinglish
- Matches student's language per message
- No manual switching needed

### ChatGPT-Style Interface

- Persistent chat history in sidebar
- Auto-generated conversation titles
- Multi-chat support with document per conversation
- Real-time typing indicators
- Message timestamps
- Markdown rendering
- Dark mode

### Admin Dashboard

- Live policy statistics
- Filter policies by category
- Real-time search
- Delete with confirmation
- Instant bot updates after changes

---

## Demo Scenarios

**Scenario 1 — Stressed Student**

> Student: "My exam is in 2 days and I've studied nothing. I'm panicking."
>
> Bot: Acknowledges the anxiety, provides a time-blocked study plan, offers to help further.

**Scenario 2 — Financial Crisis**

> Student: "Bhai fees nahi de paunga is baar"
>
> Bot: Responds in Hinglish, offers fee deferral information, drafts an application letter on request.

**Scenario 3 — Crisis Moment**

> Student: "Nothing matters anymore. I want to quit everything."
>
> Bot: Immediate empathetic response with crisis helplines (iCall, Vandrevala), no judgment, soft check-in.

**Scenario 4 — Smart Onboarding (The Wow Moment)**

> Admin drops a 7-page college handbook PDF.
>
> AI extracts 24 policies in ~2 minutes with live progress bar.
>
> Admin approves. Bot immediately uses new policies. Student asks a question about the newly added content. Bot answers with fresh knowledge.

---

## Architecture

```
┌─────────────────────────────────────────────┐
│           STUDENT INTERFACE                 │
│  Chat UI • History • Document Upload        │
└────────────────┬────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────┐
│           FLASK BACKEND                     │
│  Routing • Session • Business Logic         │
└────────┬────────────────────────┬───────────┘
         │                        │
         ↓                        ↓
┌────────────────────┐  ┌──────────────────────┐
│   AI LAYER         │  │  KNOWLEDGE LAYER     │
│  Groq + Configured │  │  College JSONs       │
│  Model             │  │                      │
│  Emotion Detection │  │  System Prompts      │
│  Crisis Safety     │  │  Policy Store        │
└────────────────────┘  └──────────────────────┘
                                 ↑
                                 │
┌─────────────────────────────────────────────┐
│           ADMIN INTERFACE                   │
│  Upload • Extract • Review • Manage         │
└─────────────────────────────────────────────┘
```

**Data Flow — Chat:**

1. Student sends message → Frontend
2. Frontend calls Flask `/chat` with message + college_id + optional document
3. Flask builds system prompt with college policies + AI personality
4. The configured Groq model processes and returns an empathetic response
5. Reply streamed back to student

**Data Flow — Smart Onboarding:**

1. Admin uploads PDF → Flask extracts text (PyPDF2/python-docx)
2. Text split into ~3000-char chunks (rate-limit safe)
3. Each chunk sent to AI with policy extraction prompt
4. AI returns structured JSON with categorized policies
5. Server-Sent Events (SSE) stream progress to frontend in real-time
6. Admin reviews → approves → merged into college JSON
7. System prompt regenerated → bot uses new policies immediately

---

## Tech Stack

| Layer | Technology |
| ----- | ---------- |
| Backend | Python 3, Flask |
| AI Engine | Groq API (`GROQ_MODEL`, default `openai/gpt-oss-20b`) |
| Document Parsing | PyPDF2, python-docx |
| Frontend | Vanilla HTML/CSS/JavaScript |
| Storage | SQLite policy store + per-college JSON seed data + browser localStorage |
| Streaming | Server-Sent Events (SSE) |
| Font | Inter (Google Fonts) |
| Deployment | Render (free tier) |

Groq model availability, pricing, and rate limits depend on your account and the
selected model.

---

## Project Structure

```
campusaid/
├── app.py                    # Main Flask app + chat endpoints
├── admin.py                  # Admin dashboard routes (separated for clarity)
├── database.py               # SQLite policy storage and migrations
├── requirements.txt          # Python dependencies
├── .env                      # API keys (never committed)
├── .env.example              # Environment variable template
├── .gitignore
│
├── colleges/                 # Multi-tenant data layer
│   ├── abc_college.json      # ABC College policies + config
│   └── xyz_institute.json    # XYZ Institute policies + config
│
├── static/
│   ├── design-system.css     # CampusAid chat/admin design tokens
│   ├── lms.css               # Unified editorial LMS and portal styles
│   ├── lms.js                # Feed, settings, and embedded CampusAid client
│   ├── portal.js             # Role-based portal sign-in
│   ├── data/
│   │   └── mockData.json     # College-keyed LMS demo content
│   └── images/               # Editorial demo media used in feed posts
│
├── templates/
    ├── portal.html           # Student/faculty/admin entry point
    ├── lms.html              # Social university workspace
    ├── index.html            # Full CampusAid chat
│   └── admin.html            # Admin policy dashboard
└── tests/                    # Flask routes, permissions, and policy tests
```

---

## Local Setup

### Prerequisites

- Python 3.10+
- Free Groq API key from [console.groq.com](https://console.groq.com)

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/Shivam-4039/campusaid.git
cd campusaid
```

**2. Create virtual environment**

```bash
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # Mac/Linux
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Set up environment variables**

Create a `.env` file in the root:

```
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
FLASK_SECRET_KEY=generate_a_long_random_value
ADMIN_PASSWORD=choose_a_private_admin_password
```

`GROQ_MODEL` selects the model used for chat, title generation, and admin policy
extraction. It defaults to `openai/gpt-oss-20b` when unset.

Generate a signing key with `python -c "import secrets; print(secrets.token_hex(32))"`.
Student and faculty access uses selectable demo identities. Admin sign-in is disabled
until `ADMIN_PASSWORD` is configured. The demo identities are not institutional
authentication; connect the university's SSO before using this for real accounts.

---

## Note for Shivam's repo

This README has been updated with the CampusAid project details and local setup instructions. The repository now contains the Flask app, admin routes, college JSON data, and frontend templates for CampusAid.


**5. Run the app**

```bash
python app.py
```

**6. Open in browser**

- Student view: `http://localhost:5000`
- LMS workspace: sign in at `http://localhost:5000` as a Student or Faculty demo user
- Admin dashboard: sign in at the portal with the configured admin password

---

## Design Decisions & Tradeoffs

Building this in limited time meant making hard choices. Here's the honest breakdown:

### What I Chose To Build

- [Selected] Deep emotional intelligence (competing chatbots feel robotic)
- [Selected] Live document extraction (biggest differentiator)
- [Selected] Multi-college architecture (proves platform scalability)
- [Selected] Bilingual support (Indian college reality)

### What I Deliberately Skipped

- [Implemented for demo] Server-side signed sessions, role checks for admin routes, and CSRF validation. Student/faculty identities remain demo accounts; production deployments should integrate institutional SSO.
- [Skipped] LMS integration — Requires college API access that isn't accessible in short timeframes. Manual document upload proves the concept.
- [Skipped] Vector database / RAG — Groq's context window is sufficient for policy databases up to 8000 chars.
- [Skipped] Faculty features — Different product entirely. Roadmap item.
- [Skipped] Custom AI training — Prompt engineering with the configured Groq model handles the domain.

### Trade-offs I Accept

- [Tradeoff] Free tier rate limits (6000 TPM) — Handled via smart chunking with delays
- [Tradeoff] Chat history in localStorage — Simpler than DB, sufficient for demo
- [Tradeoff] Manual college onboarding — But 60 seconds via PDF drop, not a real limitation

---

## UI Highlights

- **Design System** — All colors, fonts, spacing defined once, used everywhere
- **Inter Font** — The typography of choice for modern products (Vercel, Notion, GitHub)
- **Monochrome Statuses** — Listed, unlisted, draft, and destructive actions use weight and borders
- **Dark Mode** — Persistent across sessions, works on both chat and admin
- **Micro-interactions** — Hover states, fade-ins, smooth transitions
- **Empty States** — Suggestion cards guide new users
- **Real-time Feedback** — Live typing dots, progress bars, streaming updates

---

## Future Roadmap

**Short Term**

- Mobile responsive design
- Chat embedding as an iframe widget for LMS integration
- Search across chat history
- Export conversations as PDF

**Medium Term**

- College admin authentication through institutional SSO
- Faculty-facing features (assignment analysis, question bank generation)
- Voice input for accessibility
- WhatsApp integration

**Long Term**

- Real LMS API integrations (Moodle, Blackboard, Google Classroom)
- Anonymous mental health analytics for college counselors
- Multi-language expansion (Tamil, Marathi, Bengali)
- Fine-tuned model specifically for Indian college contexts

---

## By The Numbers

- **6 emotional states** — Detected and handled
- **4 policy categories** — Auto-classified
- **24 policies** — Extractable from a 7-page PDF in ~2 minutes
- **0 credit card required** — Full stack runs on free tiers

---

## License

MIT License — free to use, modify, and adapt.

Please give credit if you build on this. And if you're using it for your college — reach out. I'd love to hear about it.

---

## Contact

Built for every student who's ever felt alone at 2 AM.

If you want to collaborate, ask questions, or share how you're using CampusAid:

- GitHub: [https://github.com/Shivam-4039]
- LinkedIn: [https://www.linkedin.com/in/shivam-aditya-singh-24a203244/]
- Email: [shivamaditya_singh25@mru.ac.in]

---

**CampusAid — because no student should have to figure it out alone.**

## Unified University LMS

The portal at `/` provides separate Student, Faculty, and password-protected Admin
access. All roles use the shared workspace at `/lms`; admins see an additional Policy
Manager tab. The CampusAid assistant is available in a floating chat drawer and uses
the signed-in user's college policies.

The LMS feed is seeded from `static/data/mockData.json`, keyed by the same college IDs
as `colleges/*.json`. Feed posts, likes, comments, bookmarks, club memberships, profile
follows and requests, theme, direct messages, and CampusAid drawer history are stored
in browser local storage for demo use.
The shared workspace gives admins Campus Feed and Classroom moderation controls.
Policy data and access checks are handled by Flask and SQLite; social reactions,
comments, follows, and direct messages remain local to the demo browser.
Uploads are limited to 10 MB. Set `SESSION_COOKIE_SECURE=true` when serving the app
over HTTPS.

### Social campus features

Feed, comment, and Classroom names and avatars open campus profiles with handles,
institutional details, role badges, and post/follower/following counts. Follow and
connection-request controls persist locally. Comments expand inside each post, and
likes use an animated heart toggle.

Direct Messages are stored per college in browser local storage. The interface only
shows a conversation to its two participating demo identities; messages are not
stored on the server, encrypted, or synchronized across devices. Open a profile and
select **Message** to start a conversation.

Text-only feed posts have no media frame. An image or video frame appears only when a
post includes media; seeded campus-fest, internship, and robotics illustrations are
local SVG assets. Stories retain viewed state locally and open in a timed story viewer.

The Classroom Groups menu contains **Create Group** and **Join with Code** actions for
students. Private study groups are restricted to their members. Admins can edit,
unlist/relist, or delete policies.
Policy changes are atomically saved with a timestamped audit log, and unlisted policies
are excluded from CampusAid answers. The policy manager also supports direct policy
creation, custom categories, auto-saved drafts, status filters, live status/rule counts,
and separately editable policy rules. Drafts remain out of CampusAid answers until published.
The policy list scrolls independently of the page, starts with compact collapsed policy
headers, and expands automatically when a rule matches the live search. Search matches
are safely highlighted and can be combined with category and status filters.

Student, faculty, and admin account actions are grouped in the profile dropdown. It
provides profile/settings dialogs and a CSRF-protected logout action.

### Classroom collaboration hub

The Classroom sidebar opens a three-pane subject and group discussion workspace.
College-specific demo channels and starter messages are defined in
`static/data/mockData.json`. Students and faculty can send messages, add threaded
replies, upvote messages, and attach a sample note preview; students can create groups.
Discussion content and preferences are browser-local demo data; group membership and
access checks are handled server-side.

CampusAid chat requests include the signed-in session cookie and CSRF token. Groq
configuration, authentication, rate-limit, and timeout failures return structured
JSON errors for the chat UI instead of appearing as successful AI replies. Each chat
request rebuilds its policy context from currently listed SQLite policies, so approved
policy changes are available to the next chat request.

Run the automated checks with `python -m unittest discover -s tests -v`.