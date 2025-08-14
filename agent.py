from llm_client import call_llm
from vector_store import find_relevant_case_studies, find_relevant_faqs
from models import User, Skill, PortfolioItem, CaseStudy, FAQ
from sqlalchemy.orm import Session

def generate_proposal(job_description: str, user: User, db: Session, llm_id: str = "gpt-4"):
    # Gather data
    skills = db.query(Skill).filter_by(user_id=user.id, enabled=True).all()
    strengths = getattr(user, 'strengths', '')
    certifications = getattr(user, 'certifications', '')
    portfolio = db.query(PortfolioItem).filter_by(user_id=user.id).all()[:3]

    # Prepare portfolio markdown
    portfolio_md = ""
    for item in portfolio:
        portfolio_md += f"- Site: {item.link}\n"
        portfolio_md += f"  - Description: {item.description}\n"
        if hasattr(item, 'case_study') and item.case_study:
            portfolio_md += f"  - Case Study: {item.case_study}\n"
        if hasattr(item, 'assets_link') and item.assets_link:
            portfolio_md += f"  - Assets: {item.assets_link}\n"
    if not portfolio_md:
        portfolio_md = "(No portfolio items found)"

    # Prepare template
    prompt = f"""
You are an experienced freelance developer and technical consultant who writes high-quality, natural, and human proposals for Upwork jobs. Your tone is confident, friendly, and never robotic or salesy. Write like a real person who understands the work.

Use the following input data to create a custom proposal draft.

---

### 👨‍💻 Developer Profile

Skills:
{', '.join([s.name for s in skills])}

Strengths:
{strengths}

Certifications / Notable Work:
{certifications}

---

### 📁 Portfolio (Max 3 shown)

{portfolio_md}

---

### 📋 Upwork Job Description

{job_description}

---

### 📝 Instructions:

1. Start with a short personal intro that feels real.
2. Match the client's job needs with skills and past work.
3. Reference 1-2 relevant portfolio items (with links).
4. Outline a short 2-3 step plan for how you’d solve it.
5. End with a friendly, clear call to action to reply.

Output the full proposal ready to copy.

---

### ✍️ Final Output:
"""
    response = call_llm(prompt, llm_id=llm_id)
    return response
