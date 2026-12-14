# User Guide

## 1. Registration & Login
- **Register**: Create an account with email verification (OTP code sent via SMTP when configured) or direct registration.
- **Login**: Sign in with email and password to receive a JWT access token.
- **Password Reset**: Request a reset code via email and set a new password.

## 2. Profile & Resume
- Upload your resume (`.pdf` or `.docx`) in the **Profile / Resume** section.
- The backend parses skills, experience, and projects to personalize interview warm-up and recommendations.

## 3. Technical Interview Room
1. Select a **Subject** (e.g., DBMS, OS, CN, OOPS, DSA, DAA) and optional unit/sources.
2. Start the session. The interview begins with a **warm-up introduction** turn, followed by adaptive technical questions.
3. Choose your **Answer Mode**:
   - **Text Mode**: Type your response in the answer editor and click **Submit Answer** (or `Ctrl+Enter`).
   - **Voice Mode**: Click the microphone control to speak your answer; browser SpeechRecognition transcribes your speech and Ava speaks questions using female browser TTS.
   - **Webcam Mode**: Toggle the camera control to enable the floating bottom-right PiP preview.
4. Use the **Conversation / Transcript** panel on the right to review current Q&A and full transcript.
5. After submission, view your rubric score, **View Correct Answer**, or proceed to **Next Question**.
6. **5-Consecutive-Wrong-Answer Rule**: If 5 consecutive technical answers fall below benchmark, you are prompted to **Continue Practice** or **Conclude Interview**.
7. **PDF Report**: Download a formatted PDF summary report after completing an interview.

## 4. Coding Interview
- Navigate to **Coding Interview**, select a problem (Python, Java, or JavaScript), write code in the CodeMirror editor, **Run** against sample cases, and **Submit** for evaluation.

## 5. Admin Features
- Admins can view platform overview metrics, user/login logs, weak-topic analytics, upload syllabus documents, and rebuild subject FAISS indices.
