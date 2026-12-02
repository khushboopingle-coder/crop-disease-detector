# Translations to check (Hindi / Marathi)

Please ask a native speaker to read these lines. All texts live in `translations.json`
(look under `"hi"` → `"ui"` and `"mr"` → `"ui"` using the key shown).

## 1. New lines I wrote (not checked by a native speaker)

| Key | English | Hindi (hi) | Marathi (mr) |
|---|---|---|---|
| login_title | Welcome, farmer | स्वागत है, किसान | स्वागत आहे, शेतकरी |
| login_sub | Move your cursor over the soil and watch your farm grow. | मिट्टी पर कर्सर घुमाइए और अपना खेत बढ़ते देखिए। | मातीवर कर्सर फिरवा आणि तुमचे शेत वाढताना पाहा. |
| name_label | Your name | आपका नाम | तुमचे नाव |
| name_placeholder | Ramesh Patil | रमेश पाटिल | रमेश पाटील |
| lang_label | Language | भाषा | भाषा |
| enter_btn | Enter my farm | मेरे खेत में चलें | माझ्या शेतात चला |
| hint | Move your cursor (or finger) across the soil | मिट्टी पर कर्सर (या उंगली) घुमाइए | मातीवर कर्सर (किंवा बोट) फिरवा |
| grow_tree | + Grow a tree | + पेड़ उगाएँ | + झाड लावा |
| reset_field | Reset field | खेत साफ़ करें | शेत साफ करा |
| plants_grown | Plants grown | उगे पौधे | उगवलेली रोपे |
| back_home | ← Back to my farm | ← मेरे खेत पर वापस | ← माझ्या शेतात परत |
| home_title | Healthy crops start here | स्वस्थ फसल की शुरुआत यहीं से | निरोगी पिकांची सुरुवात इथून |
| home_title_named | Namaste {name}, your farm is ready | नमस्ते {name}, आपका खेत तैयार है | नमस्कार {name}, तुमचे शेत तयार आहे |
| brand | Krushi Guard | कृषि गार्ड | कृषी गार्ड |
| home_sub | Take a photo of a leaf… | पत्ती की फोटो लीजिए। कृषि गार्ड रोग पहचानकर बताएगा कि क्या करना है। | पानाचा फोटो काढा. कृषी गार्ड रोग ओळखून काय करायचे ते सांगेल. |
| check_btn | Check my crop | मेरी फसल जाँचें | माझे पीक तपासा |
| ask_btn | Ask a question | सवाल पूछें | प्रश्न विचारा |
| speak | Read aloud | सुनिए | ऐका |
| browse_btn | Choose photo | फोटो चुनें | फोटो निवडा |
| analyzing | Checking the leaf… | पत्ती की जाँच हो रही है… | पानाची तपासणी सुरू आहे… |
| err_read_image | Could not read this image… | यह फोटो पढ़ी नहीं जा सकी। कृपया दूसरी फोटो आज़माएँ। | हा फोटो वाचता आला नाही. कृपया दुसरा फोटो वापरून पाहा. |
| scene_label | 3D farm that grows as you move your cursor | 3D खेत जो कर्सर घुमाने पर बढ़ता है | कर्सर फिरवल्यावर वाढणारे 3D शेत |

Questions for the reviewer:
- "Reset field": is "खेत साफ़ करें" / "शेत साफ करा" clear, or is "नया खेत" / "नवीन शेत" better?

## 2. Existing lines I changed (please confirm)

| Where | Before | Now | Why |
|---|---|---|---|
| mr → crops → Peach | पीड (Peach) | पीच | "पीड" looked like a typo |
| hi → crops → Raspberry | रस्पबेरी | रास्पबेरी | spelling |
| mr → ui → fallback_advice | ends with "।" | ends with "." | Marathi uses a full stop, not the Hindi danda |
| all hi / mr numbers | ९९.५७%, ८७ हजार, ०१… | 99.57%, 87 हजार, 01… | you asked for normal digits 0-9 everywhere |

## 3. Existing lines that may need a look (not changed)

- mr → ui → conf_lbl: "आत्मविश्वास" means *self-confidence*. For a prediction score, "खात्री" or "विश्वास गुण" may be clearer.
- hi → ui → conf_lbl: "विश्वास स्कोर" is understandable; "भरोसा" is an option.
- mr → ui → gradcam_title: "एआई (AI) ने कुठे पाहिले" — check that the wording is natural Marathi.
- mr → treatments → Tomato___Late_blight: "संसर्ग केलेले झाड" — probably "संसर्ग झालेली झाडे".
- mr → treatments → Tomato___Bacterial_spot / Pepper bell: "तुषार सिंचन टाळा" — check it says "avoid overhead (sprinkler) watering".
- hi / mr → ui → brand: the app name is "कृषि गार्ड" (Hindi) and "कृषी गार्ड" (Marathi), as you asked.
- The farmer's name stays exactly as typed (it is not converted to Devanagari).
