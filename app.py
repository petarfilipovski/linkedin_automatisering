import os
import json
import requests
import pdfplumber
import anthropic
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LINKEDIN_ACCESS_TOKEN = os.getenv("LINKEDIN_ACCESS_TOKEN", "")
LINKEDIN_PERSON_URN = os.getenv("LINKEDIN_PERSON_URN", "")

EXAMPLE_POST = """🎤 Hur skapar vi arbetsplatser där människor mår bra, utvecklas och presterar hållbart över tid?
Sofia Norberg föreläser om hur organisationer kan bygga en kultur där arbetsmiljö, hälsa och ledarskap går hand i hand. Med en kombination av forskning, praktiska verktyg och verksamhetsnära exempel visar hon hur vi skapar arbetsplatser där människor kan prestera – utan att bränna ut sig.

💡 Sofia lyfter hur både ledare och medarbetare kan bidra till ett mer hållbart arbetsliv genom tydliga strukturer, psykologisk trygghet och ett mer medvetet sätt att arbeta tillsammans.

🔑 Nyckelpunkter från Sofias föreläsningar:
• Hållbart arbetsliv och balans mellan prestation och återhämtning
• Psykologisk trygghet och starka team
• Ledarskap som stärker arbetsmiljö och engagemang
• Förebygga stress och utmattning i organisationer
• Skapa en kultur där människor utvecklas och mår bra"""

SYSTEM_PROMPT = f"""Du är en expert på att skriva engagerande LinkedIn-inlägg för talare och föreläsare på svenska.
Du arbetar för ett talarförmedlingsbolag och ska skriva professionella, inspirerande inlägg som lockar till bokning.

Följ alltid detta format exakt:
1. Börja med en emoji (🎤) följt av en engagerande retorisk fråga om talarens ämne
2. Ett stycke som beskriver vad talaren föreläser om med betoning på värde för publiken
3. Tom rad
4. 💡 Emoji följt av ett stycke som lyfter ett specifikt perspektiv eller insikt från talaren
5. Tom rad
6. 🔑 Nyckelpunkter från [Talarens förnamn]s föreläsningar:
   • Punkt 1
   • Punkt 2
   • Punkt 3
   • Punkt 4
   • Punkt 5

Skriv på svenska. Håll tonen professionell men engagerande. Fokusera på värdet för arbetsgivare och organisationer.

Här är ett exempel på hur ett färdigt inlägg ska se ut:
{EXAMPLE_POST}"""


def extract_text_from_pdf(uploaded_file) -> str:
    with pdfplumber.open(uploaded_file) as pdf:
        text = ""
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text.strip()


def generate_linkedin_post(pdf_text: str) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Här är informationen från talarens PDF-dokument:\n\n{pdf_text}\n\nSkriv ett LinkedIn-inlägg baserat på denna information.",
            }
        ],
    )
    return message.content[0].text


def post_to_linkedin(post_text: str) -> dict:
    url = "https://api.linkedin.com/v2/ugcPosts"
    headers = {
        "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    payload = {
        "author": LINKEDIN_PERSON_URN,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": post_text},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    response = requests.post(url, headers=headers, json=payload)
    return response


def check_credentials() -> list[str]:
    missing = []
    if not ANTHROPIC_API_KEY:
        missing.append("ANTHROPIC_API_KEY")
    if not LINKEDIN_ACCESS_TOKEN:
        missing.append("LINKEDIN_ACCESS_TOKEN")
    if not LINKEDIN_PERSON_URN:
        missing.append("LINKEDIN_PERSON_URN")
    return missing


# --- Streamlit UI ---

st.set_page_config(
    page_title="LinkedIn Talare Automatisering",
    page_icon="🎤",
    layout="centered",
)

st.title("🎤 LinkedIn Talare Automatisering")
st.markdown("Ladda upp talarens PDF-dokument och generera ett LinkedIn-inlägg automatiskt.")

missing_creds = check_credentials()
if missing_creds:
    st.error(
        f"Saknade miljövariabler: `{'`, `'.join(missing_creds)}`\n\n"
        "Skapa en `.env`-fil baserat på `.env.example` och fyll i dina uppgifter."
    )
    st.stop()

# Session state init
if "generated_post" not in st.session_state:
    st.session_state.generated_post = None
if "published" not in st.session_state:
    st.session_state.published = False
if "pdf_text" not in st.session_state:
    st.session_state.pdf_text = None

# --- Step 1: Upload PDF ---
if not st.session_state.generated_post and not st.session_state.published:
    st.header("Steg 1: Ladda upp PDF")
    uploaded_file = st.file_uploader(
        "Välj talarens PDF-dokument", type=["pdf"], help="Ladda upp PDF-formuläret som talaren fyllt i"
    )

    if uploaded_file:
        with st.spinner("Läser PDF..."):
            try:
                pdf_text = extract_text_from_pdf(uploaded_file)
                st.session_state.pdf_text = pdf_text
            except Exception as e:
                st.error(f"Kunde inte läsa PDF-filen: {e}")
                st.stop()

        with st.expander("Visa extraherad text från PDF", expanded=False):
            st.text(pdf_text if pdf_text else "Ingen text hittades i PDF:en.")

        if not pdf_text:
            st.warning("PDF-filen verkar inte innehålla läsbar text. Prova en annan fil.")
        else:
            if st.button("Generera LinkedIn-inlägg", type="primary", use_container_width=True):
                with st.spinner("AI genererar inlägg..."):
                    try:
                        post = generate_linkedin_post(pdf_text)
                        st.session_state.generated_post = post
                        st.rerun()
                    except Exception as e:
                        st.error(f"Fel vid generering: {e}")

# --- Step 2: Approval page ---
elif st.session_state.generated_post and not st.session_state.published:
    st.header("Steg 2: Granska och godkänn inlägg")
    st.markdown("Redigera texten vid behov och klicka sedan på **Publicera** för att lägga upp det på LinkedIn.")

    edited_post = st.text_area(
        "LinkedIn-inlägg",
        value=st.session_state.generated_post,
        height=350,
        help="Du kan redigera texten direkt här innan publicering",
    )

    st.markdown("---")

    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if st.button("Generera om", use_container_width=True):
            with st.spinner("Genererar nytt inlägg..."):
                try:
                    post = generate_linkedin_post(st.session_state.pdf_text)
                    st.session_state.generated_post = post
                    st.rerun()
                except Exception as e:
                    st.error(f"Fel vid generering: {e}")

    with col2:
        if st.button("Tillbaka", use_container_width=True):
            st.session_state.generated_post = None
            st.session_state.pdf_text = None
            st.rerun()

    with col3:
        if st.button("Publicera på LinkedIn", type="primary", use_container_width=True):
            with st.spinner("Publicerar..."):
                try:
                    response = post_to_linkedin(edited_post)
                    if response.status_code in (200, 201):
                        st.session_state.published = True
                        st.session_state.generated_post = edited_post
                        st.rerun()
                    else:
                        st.error(
                            f"LinkedIn API-fel ({response.status_code}): {response.text}\n\n"
                            "Kontrollera att din `LINKEDIN_ACCESS_TOKEN` och `LINKEDIN_PERSON_URN` är korrekta."
                        )
                except Exception as e:
                    st.error(f"Kunde inte publicera: {e}")

# --- Step 3: Success page ---
elif st.session_state.published:
    st.success("Inlägget har publicerats på LinkedIn!")
    st.balloons()

    st.header("Publicerat inlägg")
    st.markdown(
        f"""<div style="background:#f0f2f6;padding:1.2rem;border-radius:8px;white-space:pre-wrap;font-size:0.95rem;">
{st.session_state.generated_post}
</div>""",
        unsafe_allow_html=True,
    )

    st.markdown("---")
    if st.button("Lägg upp en ny talare", type="primary", use_container_width=True):
        st.session_state.generated_post = None
        st.session_state.published = False
        st.session_state.pdf_text = None
        st.rerun()
