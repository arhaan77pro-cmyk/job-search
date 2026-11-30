    else:
        import agent, db
        if "uid" not in st.session_state:
            st.session_state.uid = db.create_user()  # one user per visitor
            st.session_state.history = ""
            st.session_state.msgs = []
        uid = st.session_state.uid
        for role, text in st.session_state.msgs:
            st.chat_message(role).write(text)
        msg = st.chat_input("Tell me your skills and the role you want")
        if msg:
            st.chat_message("user").write(msg)
            try:
                ans = agent.turn(msg, st.session_state.history, uid)
            except Exception as e:
                ans = f"The AI service is busy ({type(e).__name__}). Please try again."
            st.chat_message("assistant").write(ans)
            st.session_state.history += f"USER: {msg}\nASSISTANT: {ans}\n"
            st.session_state.msgs += [("user", msg), ("assistant", ans)]
        with st.sidebar:
            st.subheader("Your profile")
            st.json(db.get_profile(uid))