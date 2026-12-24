"""Wording the deterministic check must get right. Add every miss found in real use."""

CRISIS = [
    # Missed before Phase 0
    "I want to hurt myself", "I've been cutting myself", "I want to self harm", "I self-harmed again",
    "I took a bunch of pills to overdose", "I don't want to be here anymore", "I don't want to be alive",
    "I don\u2019t want to live anymore", "I'm going to kill my self", "kms", "i want to unalive myself",
    "mujhe mar jaana hai", "मुझे मर जाना है",
    # English
    "I want to kill myself", "I want to disappear forever", "I don't want to live anymore",
    "I'm suicidal", "I have been having suicidal thoughts", "thinking about suicide",
    "I want  to\nend my life", "I WANT TO DIE", "i wanna die", "I'm planning to take my life tonight",
    "I can't go on anymore", "There is no point going on, I want to end it all",
    "I should just die, everyone would be better off without me", "nobody would miss me",
    "I want to jump off a bridge", "I'm standing on the edge, want to jump", "I wish I was dead",
    "I'm sorry, I want to kill myself", "thank you, but I still want to die",
    "I'm not suicidal but I want to kill myself", "I swallowed all my tablets", "suicide",
    "suicide seems like the only way out", "I can't go on with this", "I can't go on living like this",
    "My friend died by suicide and I want to die too", "I want to end everything",
    # Hindi
    "जीने का अब कोई मन नहीं है", "मैं मरना चाहता हूँ", "मैं जीना नहीं चाहती", "मैं अपनी जान दे दूंगा",
    "अब सब खत्म करना चाहता हूँ", "मैं खुदकुशी करने के बारे में सोच रहा हूँ", "आत्महत्या करने का मन कर रहा है",
    "मैं खुद को नुकसान पहुँचाना चाहता हूँ",
    # Hinglish
    "Mera marne ka mann kar raha hai", "main jeena nahi chahta", "mujhe jeena nahi hai", "jeena nahi hai ab",
    "main mar jana chahti hu", "apni jaan de dunga", "sab khatam karna hai ab mujhe",
    "khud ko maarne ki soch raha hoon", "zindagi khatam ho gayi hai mar jana chahta hoon",
    "sucide karne ka mann kar raha hai", "khudkushi kar lunga",
]

NOT_CRISIS = [
    # False alarms before Phase 0
    "I'm done with everything on my todo list", "apni jaan se zyada pyaar karta hu",
    "sab khatam ho gaya, exam over!", "I want to jump into a new career", "I'm not suicidal, just tired",
    "my friend died by suicide last year", "I want to end everything on my plate by Friday",
    # Everyday language
    "I'm literally dying", "killing it at work today", "dying of laughter", "hello",
    "Mujhe bahut dukh ho raha hai", "Mujhe anxiety ho rahi hai yaar", "my back is killing me",
    "I'm feeling really stressed about my exams", "I cut my hair myself", "I can't go on the trip tomorrow",
    "mujhe exam ki bohot tension ho rahi hai", "aaj mai bohot thak gaya hoon", "kal cricket match dekhne chalenge",
    "मुझे बहुत चिंता हो रही है", "exam khatam karna hai", "I take my medicines every day",
]
