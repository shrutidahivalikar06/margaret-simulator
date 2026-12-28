# Margaret: Voice Practice for Aged Care Students

An AI-powered voice practice simulator designed to help aged care students develop communication, consent and dignity skills.

Students interact with **Margaret**, a fictional 82-year-old aged care resident with mild memory loss who is reluctant to have a shower.

Margaret remembers earlier parts of the conversation, responds differently depending on how the student communicates, and gradually builds or loses trust.

The application also recognises potential student distress, steps out of character when necessary, and directs the student to seek support from a trainer.

## Features

- **Voice interaction:** Students can speak naturally using their microphone and receive spoken responses.
- **Conversational memory:** Margaret remembers details shared earlier, including the student's name.
- **Adaptive behaviour:** Her responses change depending on whether the student is patient, respectful, rushed or forceful.
- **Trust system:** Trust increases or decreases based on observed communication behaviours.
- **Consent and dignity:** Margaret can refuse care and may agree to alternatives when she feels comfortable.
- **Distress detection:** The system can recognise potential student distress and direct the student to a trainer.
- **Session feedback:** Provides feedback on communication, consent and dignity, supported by examples from the conversation.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Text generation | Groq API |
| Voice and audio analysis | Gemini API |
| Speech input | Browser microphone and WAV audio |
| Speech output | Gemini text-to-speech with browser voice fallback |
| Testing | Pytest |

## Getting Started

### Requirements

- Python 3.10 or later
- A modern browser with microphone support
- A Groq API key
- A Gemini API key

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/margaret-simulator.git
cd margaret-simulator
```

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure API keys

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and add your API keys:

```env
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
```

Keep your actual API keys private. Never commit `.env` to GitHub.

### 5. Check API connectivity

```powershell
python scripts/check_setup.py
```

This checks the configured Gemini text, voice and understanding services. Groq connectivity can also be tested separately.

### 6. Start the application

```powershell
python -m uvicorn app:app --reload
```

Open your browser:

http://127.0.0.1:8000

Allow microphone access when prompted.

## How It Works

The application follows a structured conversation pipeline:

1. **Student input:** The student speaks through the browser microphone or enters text.
2. **Behaviour analysis:** The observer analyses the student's latest communication and identifies relevant behaviours.
3. **Safety screening:** Potential distress is detected through keyword screening and model-based analysis.
4. **Trust calculation:** A rule-based system updates Margaret's trust level and emotional stage.
5. **AI response:** Groq generates Margaret's next response using her personality, current mood and conversation history.
6. **Voice output:** Margaret's response is converted into speech using Gemini TTS, with a browser voice fallback.
7. **Feedback:** At the end of the session, the student receives feedback on communication, consent and dignity.

## Project Structure

```text
margaret-sim/
│
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── sim/
│   ├── config.py
│   ├── feedback.py
│   ├── gemini.py
│   ├── groq_client.py
│   ├── persona.py
│   ├── safety.py
│   ├── session.py
│   └── state.py
│
├── static/
│   ├── index.html
│   ├── app.js
│   └── style.css
│
├── scripts/
│   └── check_setup.py
│
├── tests/
│   └── test_sim.py
│
└── evals/
    ├── cases.json
    ├── make_cases.py
    └── run_eval.py
```

## Running Tests

Run automated tests:

```powershell
python -m pytest -q
```

The project includes tests for:

- Patient and pushy student interactions.
- Trust progression and consent.
- Conversation memory.
- Distress detection and safety responses.
- Feedback generation.
- Complete web application flow.

Run the model evaluation:

```powershell
python evals/run_eval.py
```

This evaluates the model's behaviour against labelled test cases. It requires API access.

Automated tests use mocked model responses, so they verify application logic rather than guaranteeing real-world AI accuracy.

## Privacy and Safety

- Margaret is entirely fictional.
- Do not enter real student or resident personal information.
- Sessions are maintained in server memory and are not intended as permanent clinical records.
- Text and audio may be transmitted to external AI providers for processing.
- Review the data handling policies of Groq and Google before using the application with sensitive information.
- This prototype is for educational practice, not clinical decision-making or a replacement for supervision by qualified care staff.

## Limitations and Future Improvements

Current limitations:

- AI responses may occasionally be inconsistent.
- Distress detection is not guaranteed to identify every situation.
- Voice quality and response times depend on external API availability.
- Trust scores are simulated training indicators, not validated clinical measurements.

Planned improvements:

- Improve consistency of memory across longer conversations.
- Strengthen voice-tone and distress evaluation.
- Add more realistic aged-care scenarios.
- Improve evaluation of consent and dignity behaviours.
- Explore offline or alternative speech-processing options.

## Author

Developed as an internship assignment to demonstrate AI-assisted simulation for aged-care communication training.

Built with the assistance of AI coding tools.