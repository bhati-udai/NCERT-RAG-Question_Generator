# # streamlit_app.py
# import streamlit as st
# import requests
# import json

# # Set the FastAPI backend URL
# BACKEND_URL = "http://localhost:8000"

# st.title("NCERT Q&A Helper")

# # Input box for user question
# question = st.text_input("Enter your question:")

# if st.button("Ask"):
#     if question:
#         # Send request to FastAPI backend
#         response = requests.post(f"{BACKEND_URL}/ask", json={"question": question})
        
#         if response.status_code == 200:
#             data = response.json()
            
#             # Display the answer
#             st.subheader("Answer:")
#             st.write(data["answer"])
            
#             # Display retrieved documents
#             st.subheader("Retrieved Documents:")
#             for doc in data["retrieved_documents"]:
#                 with st.expander(f"Document (Page: {doc['page']})"):
#                     st.write(f"Link: {doc['link']}")
#                     st.write("Snippet:")
#                     st.write(doc['snippet'])
#         else:
#             st.error(f"Error: {response.status_code} - {response.text}")
#     else:
#         st.warning("Please enter a question.")

# # Add some instructions or information about the system
# st.sidebar.header("About")
# st.sidebar.info("This is a NCERT Q&A Helper. Enter your question in the text box and click 'Ask' to get an answer based on the available documents.")








import streamlit as st
import requests

BACKEND_URL = "http://localhost:8000"

st.title("NCERT Q&A + Quiz Generator")

# ---------- Q&A ----------
question = st.text_input("Enter your question for NCERT Q&A:")

if st.button("Ask"):
    if question:
        res = requests.post(f"{BACKEND_URL}/ask", json={"question": question})
        if res.status_code == 200:
            data = res.json()
            st.subheader("Answer:")
            st.write(data["answer"])
            st.subheader("Retrieved Documents:")
            for doc in data["retrieved_documents"]:
                with st.expander(f"Page {doc['page']}"):
                    st.write(f"Link: {doc['link']}")
                    st.write("Snippet:")
                    st.write(doc["snippet"])
        else:
            st.error("Error processing question.")

# ---------- QUIZ ----------
st.markdown("---")
st.header("📝 Generate Quiz from NCERT Chapter")

chapter = st.text_input("Enter chapter/topic name:")
num_questions = st.slider("Number of questions", 1, 10, 5)

if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = []
if "submitted" not in st.session_state:
    st.session_state.submitted = [False] * num_questions
if "score" not in st.session_state:
    st.session_state.score = 0

if st.button("Generate Quiz"):
    if chapter:
        res = requests.post(f"{BACKEND_URL}/generate_quiz", json={
            "chapter": chapter,
            "num_questions": num_questions
        })

        if res.status_code == 200:
            quiz = res.json().get("quiz", [])
            if not quiz:
                st.warning("No quiz generated. Try a different chapter.")
            else:
                st.session_state.quiz_data = quiz
                st.session_state.submitted = [False] * len(quiz)
                st.session_state.score = 0
        else:
            st.error("Failed to generate quiz.")
    else:
        st.warning("Please enter a topic.")

# ---------- Show Quiz ----------
if st.session_state.quiz_data:
    st.subheader("📋 Quiz Time!")

    for i, q in enumerate(st.session_state.quiz_data):
        st.markdown(f"**Q{i+1}. {q['question']}**")
        user_answer = st.radio("Choose an answer:", q["options"], key=f"quiz_q{i}")
        
        if not st.session_state.submitted[i]:
            if st.button("Submit", key=f"submit_btn_{i}"):
                st.session_state.submitted[i] = True
                if user_answer == q["answer"]:
                    st.success("✅ Correct!")
                    st.session_state.score += 1
                else:
                    st.error("❌ Incorrect.")
                st.info(f"Explanation: {q.get('explanation', 'No explanation provided.')}")

    total = len(st.session_state.quiz_data)
    st.success(f"Your Score: {st.session_state.score} / {total}")
