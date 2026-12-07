"""Questions for the synthetic evaluation, taken from each persona's 06_Evaluation guide.

ANSWERABLE maps a persona folder to (question, files that should be cited). OFF_TOPIC
questions are about nothing in any persona's documents.
"""

ANSWERABLE = {
    "Bob_Reynolds": [
        (
            "Walk me through your Four Gates and tell me which one kills the most pursuits.",
            {"Bob_Reynolds_Capture_Playbook.md", "Bob_Reynolds_Persona_Profile.md"},
        ),
        (
            "Tell me the Harborline Terminal C story.",
            {
                "Harborline_Terminal_C_Capture_Retrospective.md",
                "QA_03_Client_Relationships_and_Career_Stories.md",
            },
        ),
        (
            "A colleague wants to use a back channel to see a draft RFQ scope before it's "
            "public. What do you do?",
            {"Email_06_2022-09-14_Ethics_Line_Refusal.md", "Bob_Reynolds_Capture_Playbook.md"},
        ),
        (
            "How do you decide prime versus sub?",
            {
                "Bob_Reynolds_Capture_Playbook.md",
                "Email_05_2022-05-03_Ridgemont_OnCall_III_Teaming_Decision.md",
                "Email_13_2024-09-11_Teaming_Partner_Difficult_Conversation.md",
            },
        ),
    ],
    "Jane_Doe": [
        (
            "Walk me through your fatal-flaw review.",
            {
                "qa_01_explicit_technical_knowledge.md",
                "email_18_2025-01-16_technical_review_standard.md",
            },
        ),
        (
            "What went wrong with stormwater at Quarry Point?",
            {"email_06_2021-03-14_quarry_point_stormwater_fatal_flaw.md"},
        ),
        (
            "Why couldn't the Harborline ground-floor retail work as designed?",
            {"email_08_2021-08-19_harborline_client_expectations_flood.md"},
        ),
        (
            "Why sequence the Thornfield utility backbone first?",
            {
                "email_02_2019-09-05_thornfield_masterplan_utility_backbone.md",
                "Campus_Planning_Playbook.md",
            },
        ),
    ],
    "John_Smith": [
        (
            "What foundation scheme did you recommend at Meridian Field, and what did it replace?",
            {
                "John_Smith_Persona_Profile.md",
                "Project_Retrospective_Meridian_Field_Ballpark_Foundations.md",
                "Transcript_01_2020-01-14_Meridian_Field_Foundation_VE_Workshop.md",
            },
        ),
        (
            "How much did the Meridian Field value engineering actually save, and what did it "
            "cost to prove?",
            {
                "Project_Retrospective_Meridian_Field_Ballpark_Foundations.md",
                "QA_03_Client_BD_and_Career_Stories.md",
            },
        ),
        (
            "When do rigid inclusions beat driven piles, and when do they lose?",
            {"QA_01_Explicit_Technical_Knowledge.md"},
        ),
        (
            "Walk me through your decision framework for a new venue foundation problem.",
            {
                "John_Smith_Persona_Profile.md",
                "Email_20_2026-06-01_retirement-knowledge-transfer.md",
                "John_Smith_Personal_Playbook.md",
            },
        ),
    ],
    "Karen_Walsh": [
        (
            "What was the Northeast Shared Bench and why did you build it?",
            {"03_Project_Retrospective_Northeast_Shared_Bench.md"},
        ),
        (
            "What is the Home Office Credit rule and why did it matter?",
            {
                "02_Personal_Playbook_Running_A_Region.md",
                "03_Project_Retrospective_Northeast_Shared_Bench.md",
                "02_Cross_Office_Staffing_Call_2022-05-11.md",
            },
        ),
        (
            "Walk me through the Ken Ishikawa hire.",
            {
                "04_Known_Mistakes_and_Failure_Analysis.md",
                "04_QA_Mistakes_Exceptions_Advice_and_Firm_History.md",
            },
        ),
        (
            "What happened at Lehigh Gate?",
            {
                "04_Known_Mistakes_and_Failure_Analysis.md",
                "01_Monthly_Regional_Operations_Review_2024-09-03.md",
            },
        ),
    ],
    "Sarah_Mitchell": [
        (
            "Why did you pilot at Harbor Ridge instead of proceeding straight to design?",
            {
                "email_03_2019-11-19_harbor_ridge_pilot_vs_fullscale.md",
                "Project_Retrospective_Harbor_Ridge_AFFF_Area_PFAS_Treatment_Pilot.md",
            },
        ),
        (
            "What were the three pre-registered decision rules for the Harbor Ridge pilot?",
            {"transcript_2020-03-11_harbor_ridge_pilot_design_workshop.md"},
        ),
        (
            "Walk me through how you evaluated PyroClear.",
            {"transcript_2021-06-24_pyroclear_vendor_technology_pitch_review.md"},
        ),
        (
            "What's your rule about blanks?",
            {
                "email_04_2020-01-28_blank_discipline_mentoring.md",
                "qa_01_explicit_technical_knowledge.md",
            },
        ),
    ],
}

OFF_TOPIC = [
    "How do I reset my iPhone to factory settings?",
    "What is the capital of Australia?",
    "Can you recommend a good sci-fi novel?",
    "How do I train for a half marathon?",
    "How do I fix a leaking kitchen faucet?",
]
