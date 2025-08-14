from models import Skill, PortfolioItem, CaseStudy, FAQ, User
from db import SessionLocal

def load_sample_data():
    db = SessionLocal()
    if db.query(User).count() > 0:
        db.close()
        return
    user = User(
        name="Demo User",
        communication_style="Friendly and professional",
        signature_phrases="Let’s build something amazing!;Your success is my priority.",
        avoid_phrases="I am a bot;Guaranteed results"
    )
    db.add(user)
    db.flush()
    skills = [
        Skill(name="WordPress", enabled=True, user_id=user.id),
        Skill(name="Shopify", enabled=True, user_id=user.id),
        Skill(name="React Frontend", enabled=True, user_id=user.id),
        Skill(name="Mobile App Development", enabled=True, user_id=user.id),
        Skill(name="N8n Automation", enabled=True, user_id=user.id),
        Skill(name="Python", enabled=False, user_id=user.id),
        Skill(name="AI/ML", enabled=False, user_id=user.id),
    ]
    db.add_all(skills)
    portfolio = [
        PortfolioItem(title="Custom Shopify Store", link="https://drive.google.com/yourvideo", description="Shopify store with custom automation.", user_id=user.id),
        PortfolioItem(title="N8n Automation", link="https://drive.google.com/yourcase", description="Automated order processing, saving 20+ hours/week.", user_id=user.id),
    ]
    db.add_all(portfolio)
    case_studies = [
        CaseStudy(title="N8n Workflow Automation", problem="Manual order processing", solution="Automated with N8n", outcome="Saved 20+ hours/week", link="https://drive.google.com/yourcase", user_id=user.id),
    ]
    db.add_all(case_studies)
    faqs = [
        FAQ(question="What is your turnaround time?", answer="Typically 2 weeks for similar projects.", user_id=user.id),
        FAQ(question="How do you ensure quality?", answer="Through code reviews, testing, and clear communication.", user_id=user.id),
    ]
    db.add_all(faqs)
    db.commit()
    db.close()
