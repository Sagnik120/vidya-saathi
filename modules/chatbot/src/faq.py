"""Mor's curated answers: where things are on the website, per role."""

# (keywords, roles, answer, link, link label). Order matters: first match wins.
_FAQ = [
    (r"\b(doubt|stuck|don'?t understand|confus|ask)\b", ("student",),
     "Stuck? 🦚 While a video plays, tap the **Ask a doubt** button (bottom-right of the classroom). My doubt-agent friends answer in seconds. "
     "Still confused after 3 tries? It goes straight to your subject teacher, who can reply with notes, a video, or a live class!",
     "/doubts", "My doubts"),
    (r"\b(path|syllabus|chapter|topic|subject|what next|start)\b", ("student",),
     "Your **Learning path** shows your board's syllabus: Subjects → Chapters → Topics, in textbook order. Start any topic, any subject, "
     "or just hit **Continue** to go to the next one. Your progress is saved automatically ✅",
     "/path", "Open learning path"),
    (r"\b(game|play|points|fun)\b", ("student",),
     "Games time! 🎮 Open **Practice Lab → Games**, pick a subject and topic, and play Quiz Rush, True/False Blitz or Match-up. "
     "Every right answer earns points for your class leaderboard.",
     "/lab?tab=games", "Play games"),
    (r"\b(simulat|lab|experiment)\b", ("student", "teacher", "admin"),
     "The **Practice Lab** has hands-on simulations for your class and subject: circuits, lenses, fractions, graphs, pH and more. "
     "Move the sliders, predict, and see what happens 🔬",
     "/lab", "Open Practice Lab"),
    (r"\b(test|exam|quiz|leaderboard|rank)\b", ("student",),
     "Your teachers' tests live in **Tests**. Finish one to see your score, rank in your class, and a detailed report of which topics to revise 🏆",
     "/tests", "My tests"),
    (r"\b(teacher|mentor|chat|message)\b", ("student",),
     "Every subject has a teacher, and you have a class teacher who watches your overall progress. Open **My doubts** to chat with them live 💬",
     "/doubts", "Chat with teachers"),
    (r"\b(notification|bell|alert)\b", ("student", "teacher", "admin"),
     "The 🔔 bell at the top shows everything important: teacher replies, new tests, live classes, escalated doubts. A dot means something new!",
     None, None),
    (r"\b(board|class|grade|cbse|icse|profile|change)\b", ("student",),
     "You can change your board (CBSE / ICSE) and class anytime in **Profile**. Your learning path updates to match instantly.",
     "/profile", "Open profile"),
    (r"\b(language|hindi|english)\b", ("student", "teacher", "admin"),
     "Switch between English and हिन्दी with the language toggle — lessons, the website and even my answers follow along 🇮🇳",
     None, None),
    (r"\b(test|exam|quiz|mcq|msq|create)\b", ("teacher",),
     "Open **Tests** in your desk → **New test**. Pick class & subject, add MCQ (one answer) or MSQ (many answers) questions, publish. "
     "Students in that class get notified; you get a full report: who's doing well, who's falling behind, and on which topics.",
     "/teacher?tab=tests", "Tests"),
    (r"\b(doubt|reply|video|notes|live|escalat)\b", ("teacher",),
     "Doubts the AI couldn't solve land in **Doubts**. Reply with text, upload notes, record a video (auto-deleted after 7 days to save space), "
     "or schedule a live class with a meeting link — the student is notified each time.",
     "/teacher?tab=doubts", "Doubts inbox"),
    (r"\b(student|progress|class|subject|report)\b", ("teacher",),
     "**My students** shows everyone you teach, filterable by subject and class, with syllabus progress, test averages and open doubts. "
     "Tap a student for their full report. Your mentees (class teacher) show their overall progress.",
     "/teacher?tab=students", "My students"),
    (r"\b(teach|subject|assign|profile|setup)\b", ("teacher",),
     "Set what you teach in **My students → Teaching profile**: board, class and subject, plus classes you're class teacher of. "
     "Students are matched to you automatically.",
     "/teacher?tab=students", "Teaching profile"),
    (r"\b(teacher|assign|mentor|reassign)\b", ("admin",),
     "Admins see every teacher in **Users → Teachers**: what they teach, their students and doubts. Click a teacher for their profile.",
     "/admin?tab=learners&view=teachers", "Teachers"),
    (r"\b(overview|stats|health|quality|live)\b", ("admin", "teacher"),
     "Teachers see **Live classrooms** and the **Mentor inbox** for their own students in their desk; admins get the school overview, AI quality and system health.",
     "/admin?tab=overview", "Overview"),
    (r"\b(sign ?up|register|account|login|password)\b", ("guest", "student", "teacher", "admin"),
     "Students sign up with their board (CBSE/ICSE) and class (6-10). Teachers and admins use the staff sign-up with their school's access code. "
     "Forgot your password? There's a reset link on the sign-in page.",
     "/signup", "Sign up"),
]

_JOKES = [
    "Why did the student bring a ladder to class? To reach the *higher* marks! 🪜",
    "Why was the math book sad? It had too many problems 📚😢",
    "What do you call a peacock who loves maths? A *pea-calculator* 🦚🧮",
    "Why did the photon skip the hotel? It was travelling light ✨",
]

_GREETS = ["Namaste! 🙏 I'm **Mor**, VidyaSaathi's peacock guide. Ask me where anything is!",
           "Hi hi! 🦚 Mor here — your guide to VidyaSaathi. What are you looking for?"]
