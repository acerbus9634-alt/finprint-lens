import json, re
from config import Config
KEYWORDS=[
("Early termination",["early termination","terminate early","leave before","break the lease"]),
("Security deposit",["security deposit","deposit shall","deposit deduction","deposit will"]),
("Late payment penalty",["late fee","late payment","penalty for delay","overdue"]),
("Lock-in period",["lock-in","lock in","minimum stay","minimum term"]),
("Automatic renewal",["automatically renew","automatic renewal","renewal unless"]),
("Notice period",["days notice","written notice","notice period"]),
("Maintenance charges",["maintenance charge","maintenance fee","repair cost"]),
("Refund conditions",["refundable","refund","non-refundable"]),
("Important deadline",["within days","deadline","due date","by no later than"])]

def demo_analysis(pages):
    clauses=[]
    for page in pages:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+",page["text"]):
            clean=" ".join(sentence.split()).strip()
            if len(clean)<25: continue
            low=clean.lower()
            match=next((name for name,terms in KEYWORDS if any(t in low for t in terms)),None)
            if not match: continue
            risk="MEDIUM"
            if any(x in low for x in ["additional penalty","forfeit","non-refundable","sole discretion","without prior notice","any amount"]): risk="HIGH"
            clauses.append({"clause_type":match,"risk_level":risk,
              "reason":"This wording may affect payments, refunds, cancellation, or obligations. Review the complete clause.",
              "exact_quote":clean[:900],"page_ref":page["page_number"],
              "suggested_action":"Ask the issuing party to clarify the amount, trigger, timeline, and exceptions in writing."})
    unique=[]; seen=set()
    for c in clauses:
        k=(c["clause_type"],c["exact_quote"],c["page_ref"])
        if k not in seen: seen.add(k); unique.append(c)
    counts={x:sum(c["risk_level"]==x for c in unique) for x in ["HIGH","MEDIUM","LOW"]}
    return {"document_type":"Agreement / administrative document",
      "summary":"Local keyword-based scan. This is demo analysis, not AI or legal review.",
      "clauses":unique,"missing_information":[],
      "overall_risk_summary":f"Detected {len(unique)} reviewable clause(s): {counts['HIGH']} high, {counts['MEDIUM']} medium, {counts['LOW']} low. Heuristic indicators only."}

def analyze_document(pages):
    if not Config.GEMINI_API_KEY: return demo_analysis(pages),"demo"
    try:
        from google import genai
        client=genai.Client(api_key=Config.GEMINI_API_KEY)
        page_text="\n\n".join(f"[PAGE {p['page_number']}]\n{p['text']}" for p in pages)
        prompt=f"""You analyze documents for informational purposes, not legal advice.
Use only supplied text. Never invent clauses, quotes, or page numbers.
Return valid JSON only: document_type, summary, clauses, missing_information, overall_risk_summary.
Each clause: clause_type, risk_level (LOW/MEDIUM/HIGH), reason, exact_quote, page_ref integer, suggested_action.
Quotes must be verbatim substrings of the cited page. Do not call terms illegal without verified legal authority.
DOCUMENT:
{page_text}"""
        response=client.models.generate_content(model=Config.GEMINI_MODEL,contents=prompt)
        raw=re.sub(r"^```(?:json)?\s*|\s*```$","",response.text.strip(),flags=re.I)
        data=json.loads(raw); verified=[]
        for c in data.get("clauses",[]):
            quote=str(c.get("exact_quote","")).strip(); page_no=c.get("page_ref")
            source=next((p["text"] for p in pages if p["page_number"]==page_no),"")
            if quote and quote in source and page_no:
                c["risk_level"]=str(c.get("risk_level","MEDIUM")).upper()
                if c["risk_level"] not in {"LOW","MEDIUM","HIGH"}: c["risk_level"]="MEDIUM"
                verified.append(c)
        data["clauses"]=verified
        for k,v in [("document_type","Unknown"),("summary",""),("missing_information",[]),("overall_risk_summary","")]: data.setdefault(k,v)
        return data,"gemini"
    except Exception as exc:
        data=demo_analysis(pages)
        data["summary"]="Gemini analysis failed. Displaying clearly labelled local demo analysis instead."
        data["overall_risk_summary"]+=f" Provider error: {type(exc).__name__}."
        return data,"demo-fallback"


def answer_question(question,pages):
    stop={"what","when","where","does","have","your","there","this","that","with","from","about","happen","will","must"}
    terms=[w for w in re.findall(r"[a-z]{4,}",question.lower()) if w not in stop]
    scored=[]
    for p in pages:
        for s in re.split(r"(?<=[.!?])\s+|\n+",p["text"]):
            s=" ".join(s.split()).strip()
            score=sum(1 for t in terms if t in s.lower())
            if s and score: scored.append((score,p["page_number"],s))
    scored.sort(reverse=True)
    if not scored:
        return {"answer":"Not mentioned in document.","quote":"","page":None,
                "explanation":"No supporting passage was found in the extracted document text."}
    passages=scored[:6]
    if Config.GEMINI_API_KEY:
        try:
            from google import genai
            client=genai.Client(api_key=Config.GEMINI_API_KEY)
            context="\n".join(f"[PAGE {pg}] {quote}" for _,pg,quote in passages)
            prompt=f"""Answer the user's question using ONLY these extracted document passages.
If the passages do not answer it, respond exactly: Not mentioned in document.
Return JSON with answer, supporting_quote, page_ref, explanation.
The supporting_quote must be copied exactly from one supplied passage and page_ref must match that passage.
Do not use outside knowledge or infer missing contract terms.
QUESTION: {question}
PASSAGES:
{context}"""
            response=client.models.generate_content(model=Config.GEMINI_MODEL,contents=prompt)
            raw=re.sub(r"^```(?:json)?\s*|\s*```$","",response.text.strip(),flags=re.I)
            data=json.loads(raw)
            quote=str(data.get("supporting_quote","")).strip()
            page=data.get("page_ref")
            source=next((pg["text"] for pg in pages if pg["page_number"]==page),"")
            if quote and quote in source:
                return {"answer":str(data.get("answer","")).strip(),"quote":quote,"page":page,
                        "explanation":str(data.get("explanation",""))}
            if str(data.get("answer","")).strip()=="Not mentioned in document.":
                return {"answer":"Not mentioned in document.","quote":"","page":None,
                        "explanation":"The retrieved passages do not state the requested information."}
        except Exception:
            pass
    _,page,quote=passages[0]
    return {"answer":"The document contains a potentially relevant statement. Review the exact wording below and its surrounding clause.",
            "quote":quote,"page":page,"explanation":"This response uses local keyword retrieval because a verified AI answer was not available. It does not fill gaps with assumptions."}


def generate_email(clause,action,tone="Polite and professional"):
    quote=clause.get("exact_quote","").strip()
    kind=clause.get("clause_type","selected clause")
    subject=f"Request for clarification regarding {kind.lower()}"
    if Config.GEMINI_API_KEY:
        try:
            from google import genai
            client=genai.Client(api_key=Config.GEMINI_API_KEY)
            prompt=f"""Draft a concise editable email. Do not invent facts, amounts, dates, or legal claims.
Action: {action}
Tone: {tone}
Clause type: {kind}
Exact clause quotation: {quote}
Return JSON with subject and body only. Do not send the email."""
            response=client.models.generate_content(model=Config.GEMINI_MODEL,contents=prompt)
            raw=re.sub(r"^```(?:json)?\s*|\s*```$","",response.text.strip(),flags=re.I)
            data=json.loads(raw)
            if data.get("subject") and data.get("body"):
                return str(data["subject"]),str(data["body"])
        except Exception:
            pass
    request=("I would appreciate it if the wording could be reviewed and, where possible, modified to make the obligations clearer."
      if action=="Request modification" else
      "Could you please clarify how this clause is applied, including the circumstances, amount (if applicable), and any exceptions?")
    body=f"""Dear Sir/Madam,

I am reviewing the document and would like to request clarification regarding this clause:

“{quote}”

{request}

Please share the clarification in writing so that I can understand the terms before proceeding.

Thank you for your time.

Kind regards,
[Your Name]"""
    return subject,body
