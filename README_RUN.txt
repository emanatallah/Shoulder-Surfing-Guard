Shoulder Surfing Guard - كل الملفات في مكان واحد (النسخة 6 - النهائية)
========================================================================

الملفات اللي جوه الفولدر ده:
  main.py, ui_log.py, stubs.py, risk.py, risk_core.py,
  face_detect.py, phone_detect.py, overlay.py,
  requirements.txt, test_risk.py, test_blur.py,
  verify_real.py, REVIEW.md, REVIEW2.md, REVIEW3.md, REVIEW4.md, REVIEW5.md
  tests/ (test_fixed.py, test_new_modules.py, test_overlay.py)

دي النسخة النهائية بعد كل المراجعات.
مفيش حاجة ناقصة غير ملف yolov8n.pt بتاع الموبايل (~6 MB)،
وده أول مرة تشغّلي فيها كشف الموبايل هينزّل لوحده لو عندك نت،
أو حطّيه جنب الملفات دي بنفسك.

ملحوظة مهمة عن الـ blur: الـ blur اللي في واجهة Streamlit
بيبلّر صورة الكاميرا بس، مش شاشتك الحقيقية. عشان تغطي الشاشة
نفسها، علّمي من الشريط الجانبي "Fullscreen screen cover".

الـ PIN بتاع الغطا:
- لازم تحطّي PIN من الشريط الجانبي الأول (Save PIN)، من غيره
  الغطا مش بيشتغل. أقل حاجة 6 حروف/أرقام، والأطول أحسن بكتير.
- الغطا بيتقفل بالـ PIN بس (Hide 30 s / Stop Guard).
  الكليك وEsc وAlt+F4 مبيعملوش حاجة.
- نسيتي الـ PIN؟ امسحي ملف overlay_pin.json من الفولدر
  وحطّي PIN جديد. مفيش reset من الواجهة عشان حد غريب ميعملوش.
- الغطا بيوقف اللي قاعد جنبك على الكيبورد، مش Task Manager
  ولا حد معاه ملفات المشروع.

عشان تعايري عتبة الـ 0.03 على فيديو حقيقي:
علّمي "Show detection debug" من الشريط الجانبي، وهتشوفي
مساحة كل وش والـ threshold، وظبطي الـ slider بين قيمة
الشخص البعيد وقيمة الشخص القريب.

حدود معروفة (مكتوبة بصراحة في REVIEW5.md):
- عتبة 0.03 لسه من غير معايرة على فيديو حقيقي.
- أكبر وش بيتعتبر المستخدم، ولو الغريب أقرب للكاميرا ممكن تتبدل الأدوار.
- مفيش كشف نظرة (gaze)، فأي حد ورا كتفك بيعدّ حتى لو مش بيبص.
- الصور JPG عادية مش مشفّرة، والحوادث الأقدم من 30 يوم بتتمسح.

تشغيل التطبيق (Windows):
  1- نزّلي Python 3.11 (مش 3.12).
  2- افتحي Terminal / CMD في الفولدر ده، واعملي:
       python -m venv venv
       venv\Scripts\activate
       pip install -r requirements.txt
  3- جرّبي المنطق الأول من غير كاميرا:
       python test_risk.py
       python test_blur.py
       python tests/test_overlay.py
  4- شغّلي:
       streamlit run main.py
  5- جرّبي الأول من غير كاميرا: Stubs + Demo frames، دوسي Start،
     جرّبي سيناريو High، البادج لازم يحمرّ، وبعدين Stop.
