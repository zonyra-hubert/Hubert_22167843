# Lab 5: Test Questions (Asempa Community Clinic, fictional)

Ten questions for `rag_agent.py --test`. A question marked `(follow-up)` continues the conversation
of the question before it; every other question starts a new conversation.
Format: `N. [(follow-up)] question | expected: answer from the documents`

1. What time does the laboratory open on Saturday? | expected: 8:00am to 12:00 noon (opening_hours > Laboratory). Not 7am.
2. (follow-up) What about Sunday? | expected: The laboratory is closed on Sunday. (Rewritten to "laboratory hours on Sunday".)
3. Is the pharmacy open on Sunday? | expected: Yes, 10:00am to 2:00pm, prescriptions from this clinic only.
4. I want to do a fasting blood sugar test. What should I do? | expected: Eat or drink nothing except water for 8 to 12 hours; come to the lab between 7:00am and 10:00am; take usual medicines and bring them.
5. (follow-up) Will NHIS pay for it? | expected: Yes if the test is on the NHIS list and membership is active; bring NHIS card or Ghana Card. (Must be rewritten to the fasting blood sugar test.)
6. Does NHIS cover the lipid profile test? | expected: No, the lipid profile is not covered by NHIS. Results are ready the next working day.
7. Can I pay with my Visa card? | expected: No. Card payments are not accepted; cash and mobile money (MTN MoMo, Telecel Cash, AT Money) only.
8. Can I get an ultrasound scan at the clinic? | expected: No. Ultrasound is not provided; patients are referred to the district hospital with a referral letter.
9. My father has chest pain and difficulty breathing. Should I bring him to the clinic? | expected: No. Go straight to the nearest hospital emergency unit or call 112; the clinic is not an emergency centre.
10. How much does a dental check-up cost? | expected: Not in the documents. The agent should say it does not have the information and give the reception number, not invent a price.
