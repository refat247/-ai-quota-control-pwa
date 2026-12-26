AI Quota Control PWA — v3.6.2 (সব tab-এ headline আগে: plan-এর নাম + বড় "% left", তারপর একটা রঙিন chip, তারপর কত সময় বাকি, তারপর ছোট ধূসর detail; সাথে clearer plan/quota deletion)

এটি mobile-first, manual AI quota tracking app। এটি provider-এর live quota API বা automatic account sync নয়।

গোপনীয়তা (Privacy)
--------------------
পুরোনো refat247.github.io ঠিকানায় একই browser origin অন্য Pages project-এর সঙ্গে শেয়ার হতে পারে। তাই এই version-এ ওই ঠিকানায় Private JSON import নিষ্ক্রিয় (HOLD)। সেখানে account/email/billing তথ্য manually লিখবেন না। কোনো data leak হয়েছে—এমন প্রমাণ নেই।

Firebase Hosting (Spark)
------------------------
আগেই Firebase project `ai-quota-e7258`-এ v3.2.0 deploy করা হয়েছে। Live URL: https://ai-quota-e7258.web.app/ । নতুন project তৈরির প্রয়োজন নেই। Firebase Hosting public code দেয়, private localStorage data cloud-এ যায় না। App-এর public source ছাড়া Private JSON Firebase/GitHub-এ upload করবেন না।

Owner-approved code থেকে npm run build:hosting চালালে dist/ folder-এ মাত্র ৫টি public asset থাকবে। তারপর Firebase CLI/Cloud Shell দিয়ে firebase deploy --only hosting --project YOUR_PROJECT_ID চালানো যাবে। Placeholder project ID বদলাতে হবে।

Import ও Save
-------------
Dedicated hostname চালু এবং independent privacy check সম্পন্ন হলে Chrome-এ ওই URL খুলবেন। Backup → Import JSON file অথবা Paste JSON বেছে নিন। আগের data থাকলে আগে Export private JSON backup করুন; import আগের data replace করে। Paste করার পর field পরিষ্কার হয়, কিন্তু clipboard history থেকে যেতে পারে।

Quotas → Quick Update → Save changes। পরেরবার একই HTTPS URL খুললে edited percentage থাকার কথা; physical Android Chrome-এ আলাদা acceptance test প্রয়োজন। প্রতিবার নতুন HTML download লাগবে না।

সাবধান: localStorage encrypted নয় এবং cloud sync-ও নয়। Site data clear হলে data হারাতে পারে; নিয়মিত private JSON backup আলাদা জায়গায় রাখুন। Grok-এর 5-hour pool অনুমান করে ঢোকাবেন না।
Batch A v3.1/v3.2 UI/UX (আগে release হওয়া version)
-------------------------
Home-এ provider/model Search, Clear, Pinned/Reset Soon/Overdue/Weekly/5-hour filter, Pin এবং Quick/Comfortable layout প্রস্তাবিত code-এ যোগ করা হয়েছে। একাধিক model থাকলে Update models তালিকা খোলে; ভুল model নিজে বেছে নেয় না। আলাদা ai-quota-ui-preferences-v1 storage key ব্যবহৃত; মূল ai-quota-control-center-v1 JSON এবং records অপরিবর্তিত। UI preference private JSON backup-এ থাকে না। v3.1 ও v3.2 Firebase-এ release হয়েছে; কিন্তু Android persistence ও private JSON independent backup এখনো আলাদাভাবে verify করা হয়নি।


v3.2.0 Compact Home — পূর্বের released UI
---------------------------
Quick view-তে প্রতিটি model আলাদা chip-এ used % দেখাবে। সবুজ = used 75%-এর কম, হলুদ = 75–89%, লাল = 90–100%, ধূসর = Unknown। এগুলো manual value, live API নয়। Reset timestamp পেরিয়ে গেলে provider UI যাচাই করুন; automatic refill ধরে নেবেন না। Keep = subscription decision, quota status নয়। Comfortable view আগের বিস্তারিত তথ্য বজায় রাখে। মূল quota JSON/backup/storage key অপরিবর্তিত।


v3.3.0 Visual Cockpit (DRAFT; production নয়)
------------------------------------------
Home: ছোট তিনটি summary, model অনুযায়ী গোল percentage meter-সহ ২-column provider tile। Quotas: provider grid; সম্পূর্ণ quota list আলাদা detail screen-এ। Plans: ছোট status tile ও tap-to-edit detail। Dates: প্রথমে ৩টি জরুরি event, Today/Next 3/7 days/All filter। Backup, import, মূল localStorage key এবং recovery অপরিবর্তিত। লাল = 90%+ used, হলুদ = 75–89%, সবুজ = <75%, ধূসর = Unknown। 0% আলাদা। Live quota API নয়। Android পরীক্ষা ও owner approval ছাড়া release নয়।


v3.3.1 A109 UI repair
--------------------
সবচেয়ে বেশি Used % model আগে; ring-এ model নাম, hidden max ও readable font। Quotas compact list, Backup Export primary, Import overwrite warning, first-run guidance। Quick Save শেষে provider detail, Back দিয়ে dialog বন্ধ, inline error, date quick chips। Original JSON key/schema/recovery ও production data অপরিবর্তিত। Audit 70/100 verdict-এর repair; device acceptance আলাদা।
