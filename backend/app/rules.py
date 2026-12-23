"""
rules.py — the law snippets, synthetic supplier registry and demo notice that the loops use.

EXPLAIN (for Q&A):
  - RULES are short summaries of real CGST provisions in our own words, with the citation.
    Every AI prompt includes the relevant ones and every output must cite them (PRD 8.4).
    They are summaries for the prototype, not legal advice; the CA checks before filing.
  - SUPPLIERS is a fake GSTIN-status lookup (production: public GSTIN search, PRD 9.2).
  - DEMO_NOTICE is a synthetic show-cause notice for A-112 (demo scene 2.5-4 min).
  - TEMPLATES give every explanation in English, Hindi and Marathi WITHOUT the LLM, using the real
    numbers. Gemini improves the wording when it is available; the numbers always come from code.
"""

RULES = {
    "21A": {"cite": "CGST Rule 21A(2A)",
            "text": "Registration can be suspended if GSTR-1 and GSTR-3B (or GSTR-2B and GSTR-3B) show significant "
                    "differences. Notice in FORM REG-31; the taxpayer gets 30 days to explain."},
    "16_2_aa": {"cite": "CGST Act s.16(2)(aa) and Rule 36(4)",
                "text": "Input tax credit can be claimed only for invoices the supplier has reported in GSTR-1, "
                        "which then appear in the buyer's GSTR-2B."},
    "16_4": {"cite": "CGST Act s.16(4)",
             "text": "Credit for an invoice can still be claimed in a later month, up to 30 November after the end "
                     "of the financial year, so deferring it is safe."},
    "itc04": {"cite": "CGST Act s.143 and Rule 45(3)",
              "text": "A unit that sends goods to job workers must file FORM ITC-04 (annually by 25 April if "
                      "turnover is up to Rs 5 crore; half-yearly above that)."},
    "125": {"cite": "CGST Act s.125",
            "text": "General penalty of up to Rs 25,000 for a breach with no separate penalty, such as a missed "
                    "ITC-04."},
    "126": {"cite": "CGST Act s.126",
            "text": "No penalty for minor breaches or easily rectifiable procedural mistakes made without fraudulent "
                    "intent or gross negligence (minor = tax involved under Rs 5,000). A hearing must be given "
                    "and the reasons stated."},
}

# Fake GSTIN registry. Status as a public GSTIN search would show it.
SUPPLIERS = {
    "27DEMOY0042B1Z5": {"name": "Shree Ganesh Yarn Traders (DEMO)", "status": "active",
                        "gstr1_filed_till": "2026-11", "linked_to_flagged": False},
    "27DEMOY0077C1Z2": {"name": "Om Sai Dyeing Works (DEMO)", "status": "active",
                        "gstr1_filed_till": "2026-12", "linked_to_flagged": False},
    "27DEMOS0201A1Z1": {"name": "Unit S-201 trading (DEMO)", "status": "active",
                        "gstr1_filed_till": "2026-12", "linked_to_flagged": True},
    "27DEMOY0013D1Z9": {"name": "Laxmi Yarn Agency (DEMO)", "status": "cancelled",
                        "gstr1_filed_till": "2026-06", "linked_to_flagged": False},
}

# The bill A-112 photographs in the demo (also drawn as data/samples/bill_a112.png).
SAMPLE_BILL = {
    "supplier_name": "Shree Ganesh Yarn Traders (DEMO)",
    "supplier_gstin": "27DEMOY0042B1Z5",
    "invoice_no": "SGY/1187",
    "invoice_date": "2026-12-09",
    "description": "Cotton yarn 40s, 380 kg",
    "taxable_value": 76200,
    "cgst": 1905,
    "sgst": 1905,
    "igst": 0,
    "total_tax": 3810,
}

DEMO_NOTICE = """SHOW CAUSE NOTICE  (DEMO - synthetic, not a real notice)
Office of the Superintendent, CGST Range-IV, Bhiwandi Division (DEMO)
Ref: DEMO/BHW/ITC04/2026/0112          Date: 15-12-2026

To: Proprietor, Unit A-112 (Powerloom), GSTIN 27DEMOA0112A1ZX

Subject: Non-filing of FORM GST ITC-04 for FY 2025-26

It is observed from the records that you sent goods (yarn and grey fabric) to job workers during
FY 2025-26 but have not filed FORM GST ITC-04 as required under Section 143 of the CGST Act, 2017
read with Rule 45(3) of the CGST Rules, 2017.

You are directed to show cause within 30 days of this notice why a penalty of Rs 25,000 under
Section 125 of the CGST Act, 2017 should not be imposed on you.

Last date to reply: 14-01-2027.
"""

TEMPLATES = {
    "gstr1_3b_gap": {
        "en": "Your sales return (GSTR-1) shows Rs {gstr1:,} tax but GSTR-3B shows only Rs {gstr3b:,}. "
              "Pay the Rs {gap:,} difference in 3B, or this gap can lead to suspension under Rule 21A.",
        "hi": "आपकी बिक्री रिटर्न (GSTR-1) में टैक्स ₹{gstr1:,} है, लेकिन GSTR-3B में सिर्फ ₹{gstr3b:,}। "
              "3B में ₹{gap:,} का अंतर भरें, वरना नियम 21A के तहत रजिस्ट्रेशन निलंबित हो सकता है।",
        "mr": "तुमच्या विक्री रिटर्नमध्ये (GSTR-1) कर ₹{gstr1:,} आहे, पण GSTR-3B मध्ये फक्त ₹{gstr3b:,}. "
              "3B मध्ये ₹{gap:,} चा फरक भरा, नाहीतर नियम 21A नुसार नोंदणी निलंबित होऊ शकते.",
    },
    "itc_excess_2b": {
        "en": "You are claiming Rs {claimed:,} input credit but only Rs {itc2b:,} is in your GSTR-2B. "
              "Claim Rs {itc2b:,} now; the other Rs {excess:,} can be claimed in a later month once it appears.",
        "hi": "आप ₹{claimed:,} इनपुट क्रेडिट ले रहे हैं, लेकिन आपके GSTR-2B में सिर्फ ₹{itc2b:,} है। "
              "अभी ₹{itc2b:,} लें; बाकी ₹{excess:,} बाद के महीने में लें, जब यह 2B में दिख जाए।",
        "mr": "तुम्ही ₹{claimed:,} इनपुट क्रेडिट घेत आहात, पण तुमच्या GSTR-2B मध्ये फक्त ₹{itc2b:,} आहे. "
              "आता ₹{itc2b:,} घ्या; उरलेले ₹{excess:,} नंतरच्या महिन्यात घ्या, जेव्हा ते 2B मध्ये दिसेल.",
    },
    "bill_not_in_2b": {
        "en": "{supplier} has not reported bill {invoice} (tax Rs {tax:,}) yet, so it is not in your GSTR-2B. "
              "We have drafted a message asking them to file GSTR-1.",
        "hi": "{supplier} ने बिल {invoice} (टैक्स ₹{tax:,}) अभी अपलोड नहीं किया है, इसलिए यह आपके GSTR-2B में नहीं है। "
              "उन्हें GSTR-1 भरने के लिए संदेश तैयार है।",
        "mr": "{supplier} ने बिल {invoice} (कर ₹{tax:,}) अजून अपलोड केलेले नाही, त्यामुळे ते तुमच्या GSTR-2B मध्ये नाही. "
              "त्यांना GSTR-1 भरण्यासाठी संदेश तयार आहे.",
    },
    "supplier_risk": {
        "en": "Supplier {supplier} is {status}. Credit from this supplier may be blocked; check before paying them.",
        "hi": "सप्लायर {supplier} की स्थिति: {status}। इस सप्लायर का क्रेडिट रुक सकता है; भुगतान से पहले जाँच लें।",
        "mr": "पुरवठादार {supplier} ची स्थिती: {status}. या पुरवठादाराचे क्रेडिट अडकू शकते; पैसे देण्यापूर्वी तपासा.",
    },
    "itc04_due": {
        "en": "You send goods to job workers but ITC-04 is not filed. File it now; a missed ITC-04 can bring a "
              "penalty of up to Rs 25,000.",
        "hi": "आप जॉब वर्कर को माल भेजते हैं, लेकिन ITC-04 नहीं भरा है। अभी भरें; ITC-04 छूटने पर ₹25,000 तक जुर्माना हो सकता है।",
        "mr": "तुम्ही जॉब वर्करकडे माल पाठवता, पण ITC-04 भरलेले नाही. आत्ताच भरा; ITC-04 चुकल्यास ₹25,000 पर्यंत दंड होऊ शकतो.",
    },
    "approve_prompt": {
        "en": "Tap Approve to use the corrected figures. Nothing is filed without you.",
        "hi": "सही आंकड़े इस्तेमाल करने के लिए 'मंज़ूर' दबाएँ। आपकी मंज़ूरी के बिना कुछ भी फ़ाइल नहीं होगा।",
        "mr": "योग्य आकडे वापरण्यासाठी 'मंजूर' दाबा. तुमच्या मंजुरीशिवाय काहीही फाइल होणार नाही.",
    },
}

NOTICE_EXPLAIN = {
    "itc04_penalty": {
        "en": "This is a show-cause notice, not a final penalty. The officer says you sent yarn and fabric to job "
              "workers in FY 2025-26 but did not file ITC-04. They propose a penalty of up to Rs 25,000. You have "
              "until {deadline} to reply. Your CA can file the missing ITC-04 now and ask for no penalty because "
              "it is a first, easily fixed paperwork mistake with no tax loss (Section 126).",
        "hi": "यह कारण बताओ नोटिस है, अंतिम जुर्माना नहीं। अधिकारी कह रहे हैं कि आपने 2025-26 में जॉब वर्करों को धागा और कपड़ा "
              "भेजा, लेकिन ITC-04 नहीं भरा। वे ₹25,000 तक जुर्माने का प्रस्ताव कर रहे हैं। जवाब देने की आखिरी तारीख {deadline} है। "
              "आपका CA अभी छूटा हुआ ITC-04 भर सकता है और जुर्माना न लगाने की माँग कर सकता है, क्योंकि यह पहली, आसानी से सुधरने वाली "
              "कागज़ी गलती है और इसमें टैक्स का कोई नुकसान नहीं हुआ (धारा 126)।",
        "mr": "ही कारणे दाखवा नोटीस आहे, अंतिम दंड नाही. अधिकारी म्हणतात की तुम्ही 2025-26 मध्ये जॉब वर्करकडे सूत आणि कापड "
              "पाठवले, पण ITC-04 भरले नाही. ते ₹25,000 पर्यंत दंडाचा प्रस्ताव करत आहेत. उत्तर देण्याची शेवटची तारीख {deadline} आहे. "
              "तुमचे CA आत्ताच राहिलेले ITC-04 भरू शकतात आणि दंड न लावण्याची विनंती करू शकतात, कारण ही पहिली, सहज दुरुस्त होणारी "
              "कागदी चूक आहे आणि करात कोणतेही नुकसान झालेले नाही (कलम 126).",
    },
}
