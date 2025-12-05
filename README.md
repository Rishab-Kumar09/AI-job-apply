# 🤖 AI Job Apply Bot

Automated job application bot for LinkedIn and Indeed using AI-powered decision making.

## ✨ Features

- **AI-Powered Job Filtering**: Uses GPT-4 Vision to analyze job postings against your resume
- **Smart Form Filling**: AI reads your resume to fill application forms honestly
- **Multi-Platform**: Works with LinkedIn Easy Apply and Indeed Apply
- **Anti-Detection**: Uses undetected-chromedriver with persistent profiles
- **Rate Limit Detection**: Automatically stops when platforms limit applications
- **Duplicate Prevention**: Won't apply to same company+title twice
- **Save for Later**: Saves jobs it can't complete for manual follow-up

## 🎯 Target Jobs

Configurable job titles including:
- AI First Developer
- Prompt Engineer
- Software Engineer
- Full Stack Developer
- Web Developer
- And more...

## ⚙️ Setup

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Create `.env` file:**
```env
# AI Keys (required)
OPENAI_API_KEY=your_key_here

# Job Search
JOB_TITLES=AI First Developer,Software Engineer,Full Stack Developer
JOB_LOCATION=United States
REMOTE_ONLY=true

# Daily Limits
LINKEDIN_DAILY_LIMIT=25
INDEED_DAILY_LIMIT=25
```

3. **Add your resume:**
   - Place `resume.pdf` in `data/resumes/`

4. **Update profile:**
   - Edit `config/profile.json` with your details

## 🚀 Usage

```bash
cd job-bot
python main.py
```

Select from menu:
- [1] Run LinkedIn bot
- [2] Run Indeed bot  
- [3] Run BOTH (50 applications/day)
- [4] View stats
- [5] Exit

## 📁 Structure

```
job-bot/
├── config/
│   ├── settings.py      # Environment config
│   └── profile.json     # Your personal info
├── core/
│   ├── browser.py       # Browser automation
│   ├── database.py      # SQLite tracking
│   ├── filters.py       # AI job filtering
│   ├── ai_helper.py     # Cover letter generation
│   └── vision_helper.py # GPT-4 Vision integration
├── platforms/
│   ├── linkedin.py      # LinkedIn Easy Apply
│   └── indeed.py        # Indeed Apply
├── data/
│   ├── resumes/         # Your resume(s)
│   └── cookies/         # Login sessions
└── main.py              # Entry point
```

## ⚠️ Important Notes

- **Don't close the browser** while bot is running
- LinkedIn limits ~25-30 Easy Apply per day
- Use **Ctrl+C** to stop the bot gracefully
- The bot is honest - it won't lie about skills not in your resume

## 🔒 Privacy

- `.env` file with API keys is gitignored
- `data/` folder with cookies/database is gitignored
- Your resume and personal info stay local

## 📝 License

MIT License - Use responsibly!

---

Built with ❤️ using Python, Selenium, and GPT-4 Vision

