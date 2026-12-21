# Decisions

Your words, not Claude's. One or two sentences each. In class you explain them without the screen.

## Step 1

### Before you write code: how will your bot choose the room, the hour and the price?
הבוט בוחר חדר אקראי מבין החדרים שמתאימים לצורך (גודל, מסך וזמן פנוי), ושעה אקראית מבין השעות הפנויות בו. המחיר הוא שליש מערך הצורך, כדי לשמור קרדיטים. בחרתי באקראי כדי שבוטים אחרים לא יזהו את דפוס הפעולה שלי, וכדי להתנגש איתם פחות.

### Your prediction: which of your three rules will fail first, and why?

### What failed in practice, and what did you change because of it?

### Which bugs did you find in the code you got? For each one: what did you see in the match, and what was the cause?

### Score before and after that change (from the check)

לפני: 25.0 נקודות ו-0 מקומות ראשונים מתוך 40, כי הבוט לא הציע כלום ורק שמר את הקרדיטים. אחרי: 113.9 נקודות ו-30 מקומות ראשונים.

### One thing Claude suggested and you did not accept, and why

### The three hidden tasks: what do you think they are, and what did you do about them?
1. חוק שמשתנה: אם קרדיטים שנשארים יהיו שווים 0, הבוט שלי ימשיך לחסוך סתם, כי כל כמות כפול 0 זה 0. במצב כזה הוא היה צריך להציע יותר משליש מהערך. עוד לא טיפלתי בזה בקוד.

2. יריבים אחרים: מול כל הכיתה יהיו יותר הצעות על אותם חדרים, והבוט שלי עלול להפסיד חדרים כי הוא מציע רק שליש מהערך. מה שעשיתי: הוא בוחר חדר ושעה באקראי, כדי להתנגש פחות עם אחרים.

3. מה יודעים עליי: יריב רואה את המחירים שזכיתי בהם ומבין שהם נמוכים, ולכן הוא יכול להציע קצת יותר ולנצח אותי, כי הבוט שלי לא מעלה את המחיר. הוא לא יודע כמה הצורך שווה לי, ולא יכול לנחש חדר ושעה כי הם אקראיים.
## Step 2

### Which step 1 decision stopped working against the crowd, and why?

### When does your bot accept an offer? Write it as a rule, without code.

### One criterion in your strategy.md that Claude understood differently from you. What did you change?

### The three hidden tasks: what do you think they are, and what did you do about them?

## Step 3

### Which fault did your first tests miss, and why?

### One comment you got in the review, and what you did with it

### What in your bot would you not trust in the tournament?

### The three hidden tasks: what do you think they are, and what did you do about them?
