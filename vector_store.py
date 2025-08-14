# Demo vector store using simple keyword matching (replace with Chroma, Qdrant, etc. for real use)
def find_relevant_case_studies(job_description, case_studies, top_k=1):
    # In a real system, use embeddings and vector search
    # Here, just match keywords for demo
    job_words = set(job_description.lower().split())
    scored = []
    for case in case_studies:
        score = sum(1 for w in job_words if w in (case.problem + ' ' + case.solution + ' ' + case.outcome).lower())
        scored.append((score, case))
    scored.sort(reverse=True, key=lambda x: x[0])
    return [x[1] for x in scored[:top_k]] if scored else []

def find_relevant_faqs(job_description, faqs, top_k=2):
    # Simple keyword match for demo
    job_words = set(job_description.lower().split())
    scored = []
    for faq in faqs:
        score = sum(1 for w in job_words if w in (faq.question + ' ' + faq.answer).lower())
        scored.append((score, faq))
    scored.sort(reverse=True, key=lambda x: x[0])
    return [x[1] for x in scored[:top_k]] if scored else []
