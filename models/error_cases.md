# Error analysis - hand-inspection sheet

Each case was inspected by hand; the shared patterns are summarised at the end.

## False positives - human text flagged as AI (10)

### 1. `hc3_0013033_c93eccb96dae`
- source: hc3 | domain: reddit_eli5 | generator: human | tokens: 163 | P(AI) = 0.999 | also wrong in 6/6 other models
- looks like the other class on: Yule's K=261 (human avg 127, AI avg 153); Exclamation ratio=0.0012 (human avg 0.000139, AI avg 0.00021); Comma ratio=0.012 (human avg 0.00697, AI avg 0.00917)
> When visible light comes into contact with an object , the light is either absorbed or reflected by the object based on the wavelength of the light . The color we perceive is the combination of all wavelengths being reflected by the object . So , blue paint reflects a range of wavelengths of blue light , and yellow paint reflects a range of wavelengths of yellow light . When you mix the paint , the color perceived is the combination of wavelengths that are reflected by both the yellow and blue paints . For us , that color is green . Now , you might be asking , " What if the two paints do n't reflect any of the same wavelengths ? " This is possible , and results in black ! Black pigment is th...
- Notes: Explanatory science answer in a calm textbook register; many 'can be'/'is' definitions and a high comma rate look like ChatGPT's ELI5 style. HC3 tokenised spacing (' ,' ' n't') did not save it.

### 2. `hc3_0073843_297bcdd2f18b`
- source: hc3 | domain: wiki_csai | generator: human | tokens: 148 | P(AI) = 0.999 | also wrong in 6/6 other models
- looks like the other class on: human_phrase_rate=0.662 (human avg 15.4, AI avg 6.98); Comma ratio=0.0152 (human avg 0.00697, AI avg 0.00917); SMOG index=15 (human avg 11.2, AI avg 13.3)
> 3D pose estimation is a process of predicting the transformation of an object from a user-defined reference pose, given an image or a 3D scan. It arises in computer vision or robotics where the pose or transformation of an object can be used for alignment of a computer-aided design models, identification, grasping, or manipulation of the object. The image data from which the pose of an object is determined can be either a single image, a stereo image pair, or an image sequence where, typically, the camera is moving with a known velocity. The objects which are considered can be rather general, including a living being or body parts, e.g., a head or hands. The methods which are used for determ...
- Notes: Wikipedia-style definition (wiki_csai): dense technical vocabulary and long words push SMOG and commas up; encyclopaedic prose is close to what LLMs are trained on, so the register overlaps.

### 3. `hc3_0052873_c69c594f9685`
- source: hc3 | domain: reddit_eli5 | generator: human | tokens: 188 | P(AI) = 0.998 | also wrong in 6/6 other models
- looks like the other class on: Yule's K=266 (human avg 127, AI avg 153); ai_phrase_rate=9.88 (human avg 4.35, AI avg 11.8); Syllables per word=1.72 (human avg 1.46, AI avg 1.59)
> All republics are democracies , but not all democracies are republics . Therefore , anyone who says that the United States is a republic but not a democracy is just incorrect . The United States is a republic because the head of state and the head of government is based on the people 's choice and not appointment or inheritance . The United States is also a democracy because who forms the government and who is the head of that government is based on the people 's choice . However , a country like Canada is a democracy but not a republic . Canada is a democracy because Canadian citizens choose who represents them in the government . However , Canada is not a republic , because its official he...
- Notes: Balanced, structured argument ('Therefore', 'However', repeated definitions) - the connective-heavy, even tone the AI-phrase lexicon was built to catch, written by a human.

### 4. `hc3_0006994_b8d1a81517da`
- source: hc3 | domain: reddit_eli5 | generator: human | tokens: 123 | P(AI) = 0.998 | also wrong in 6/6 other models
- looks like the other class on: ai_phrase_rate=12.8 (human avg 4.35, AI avg 11.8); human_phrase_rate=3.67 (human avg 15.4, AI avg 6.98); Yule's K=185 (human avg 127, AI avg 153)
> Well the reason we can reduce light to a particle is because it is a particle , and also a wave . Confused ? Essentially , when we observe certain things about light , it conforms to our classical descripition of a particle , and sometimes , it is our classical description of a wave . The biggest reason light can be considered a particle is because 50 - 100 years ago figured that light 's energy can be quantized . This means that the value of light 's energy can only be integer multiples of a certain number . The only way for light to have quantized energy levels was for us to treat it as a particle in certain circumstances .
- Notes: Short explanatory answer using AI-leaning phrases ('can be considered', 'this means that'); few casual markers, so the human-phrase rate is low.

### 5. `hc3_0010276_e7c0a9a1845f`
- source: hc3 | domain: reddit_eli5 | generator: human | tokens: 159 | P(AI) = 0.997 | also wrong in 6/6 other models
- looks like the other class on: ai_phrase_rate=11.8 (human avg 4.35, AI avg 11.8); Comma ratio=0.0136 (human avg 0.00697, AI avg 0.00917); Exclamation ratio=0.00136 (human avg 0.000139, AI avg 0.00021)
> Binary is a different form of counting . The standard counting system , 1 , 2 , 3 etc is a decimal system and you count with units , tens , hundreds etc . Binary is different and instead of everything being in 10s , it is in 2s . You can match a binary number to any decimal number like so : binary decimal 00 0 01 1 10 2 11 3 etc . The 1s and 0s are represented by a switch in the computer , 1 is on and 0 is off . This means that a combination of these switches can make any number . When a certain number is made by these switches , a certain action will happen such as a pixel on the screen being on or off . By rapidly computing millions of these different numbers , the computer is able to form...
- Notes: Step-by-step technical explanation ('such as', 'this means that') with a worked example; procedural explaining is a register shared by humans on ELI5 and ChatGPT.

### 6. `hc3_0018220_d48cd41ab81b`
- source: hc3 | domain: reddit_eli5 | generator: human | tokens: 94 | P(AI) = 0.997 | also wrong in 6/6 other models
- looks like the other class on: ai_phrase_rate=11.6 (human avg 4.35, AI avg 11.8); Yule's K=200 (human avg 127, AI avg 153); human_phrase_rate=8.14 (human avg 15.4, AI avg 6.98)
> Entropy in everyday language would be defined as randomness or chaos . As for the thermodynamic term , entropy is the amount by which the heat degrades(looses its ability to do work ) as it moves from a higher temperature to a lower temperature . In simpler terms , if you have a hot heat source , you have greater potential to do work , as opposed to a colder heat source . The potential that is lost as the heat moves from the hot source to a colder source is called entropy .
- Notes: Very short (94 tokens) formal definition of entropy; with so few words, two or three AI-leaning phrases dominate the phrase rate.

### 7. `hc3_0080481_eaa7fc83731e`
- source: hc3 | domain: finance | generator: human | tokens: 143 | P(AI) = 0.997 | also wrong in 6/6 other models
- looks like the other class on: ai_phrase_rate=15 (human avg 4.35, AI avg 11.8); SMOG index=13.8 (human avg 11.2, AI avg 13.3); Sentence length (std)=13.7 (human avg 8.74, AI avg 8.92)
> I have found a good explanation here: URL Financing is calculated by taking the overall position size, and multiplying it by (LIBOR + say 2%) and then dividing by 365 x the amount of days the position is open. For instance, the interest rate applicable for overnight long positions may be 6% or 0.06. To calculate how much it would cost you to hold a long position for X number of days you would need to make this 'pro rata' meaning that you would need to divide the 0.06 by 365 and multiply it by X days and then multiply this by the trade size. So for example, for a trade size of $20,000, held for 30 days, the interest cost would be about $98.6. It is important to note that due to financing, lon...
- Notes: Finance answer that literally uses 'It is important to note' and 'for example' - the human writer uses the exact phrases most associated with ChatGPT.

### 8. `hc3_0043085_0fc9449285cd`
- source: hc3 | domain: reddit_eli5 | generator: human | tokens: 247 | P(AI) = 0.996 | also wrong in 5/6 other models
- looks like the other class on: Mean word length=5.26 (human avg 4.44, AI avg 4.77); Yule's K=245 (human avg 127, AI avg 153); Syllables per word=1.71 (human avg 1.46, AI avg 1.59)
> According to Regulation 21 of Chapter III of the Convention for the Safety of Life at Sea of 1974 ( SOLAS 74 ): > 1.1 Passenger ships engaged on international voyages which are not short international voyages shall carry : > 1.1.1 Partially or totally enclosed lifeboats complying with the requirements of section 4.5 or 4.6 of the Code on each side of such aggregate capacity will accommodate not less than 50 % of the total number of person onboard . * * The Administration , may permit the substitution of lifeboats by liferafts of equivalent total capacity provided that there shall never be less than sufficient lifeboats on each side of the ship to accommodate 37.5 % of the total number of per...
- Notes: Mostly quoted legal text (SOLAS regulation), not the poster's own words: long words and high Yule's K come from the quoted regulation.

### 9. `hc3_0074247_8e2126121b53`
- source: hc3 | domain: wiki_csai | generator: human | tokens: 50 | P(AI) = 0.994 | also wrong in 6/6 other models
- looks like the other class on: Mean word length=5.85 (human avg 4.44, AI avg 4.77); Yule's K=312 (human avg 127, AI avg 153); Syllables per word=1.9 (human avg 1.46, AI avg 1.59)
> The Department of Computer Science and Technology, formerly the Computer Laboratory, is the computer science department of the University of Cambridge. As of 2007[update] it employed 35 academic staff, 25 support staff, 35 affiliated research staff, and about 155 research students. The current Head of Department is Professor Ann Copestake.
- Notes: Wikipedia sentence about a university department, only 50 tokens; formal, name-heavy, no personal voice - nothing in the features marks it as human.

### 10. `daigt_v2_0011725_fb0de82f54ab`
- source: daigt_v2 | domain: Facial action coding system | generator: human | tokens: 210 | P(AI) = 0.992 | also wrong in 6/6 other models
- looks like the other class on: ai_phrase_rate=9.43 (human avg 4.35, AI avg 11.8); Sentence length (mean)=35.3 (human avg 20.6, AI avg 23.9); Sentence length (std)=12.1 (human avg 8.74, AI avg 8.92)
> The use of this technology to read the emotional expressions of students in a classroom is valuable because student can know what other people are feeeling just by taking a picture.  In the text it states that "Using video imagery, the new emotion-recognition software tracks these facial movements-in a real face..." This mean that this Dr. Huang can take a picture and can tell how you or a friend are feeling. Another example in the text its states that "By weighting the different units, the software can even identify mixed emotions." This means that when someone takes a picture or paints one of you, they can tell if you are happy, sad, anrgy, worried, or evean scared. Final example is that i...
- Notes: Student essay that quotes the source article at length; the quoted formal sentences inflate sentence length and AI-phrase rate, while the student's own errors ('feeeling', 'anrgy') are not features the model uses.

## False negatives - AI text that passed as human (10)

### 1. `daigt_v2_0028259_efce67c35410`
- source: daigt_v2 | domain: Summer projects | generator: mistral7binstruct_v2 | tokens: 428 | P(AI) = 0.000 | also wrong in 6/6 other models
- looks like the other class on: Burstiness (CV)=0.694 (human avg 0.443, AI avg 0.361); human_phrase_rate=18.2 (human avg 15.4, AI avg 6.98); Syllables per word=1.31 (human avg 1.46, AI avg 1.59)
> Should some people believe in praising a student's work to build self-esteem, even if the work is not the student's best effort? They believe that students must be self-confident in order to learn. I agree with students must be self-confident because its better to grow in life then stay in the same place over and over again. If a student does not believe in what he or she can do then that student will not be able to compete things in that student's life time. Also a builds a great mindset for the student to keep moving forward. Students should have self-esteem for a successful life.  If a student doesn't believe in what he or she can do then that student will not be able to compete things in...
- Notes: Mistral prompted to imitate a weak student: repetition, grammar slips ('compete things', 'then' for 'than'), uneven sentences (high burstiness) - a deliberately humanised generator.

### 2. `hc3_0028219_525098f73807`
- source: hc3 | domain: reddit_eli5 | generator: chatgpt | tokens: 59 | P(AI) = 0.001 | also wrong in 6/6 other models
- looks like the other class on: Type-token ratio=0.746 (human avg 0.602, AI avg 0.506); Hapax ratio=0.559 (human avg 0.441, AI avg 0.329); human_phrase_rate=16.9 (human avg 15.4, AI avg 6.98)
> Fingernails turn white when the blood flow to the fingertips is decreased. When this happens, the nails do not get as much oxygen and nutrients as they need, so they change color. This is usually not a problem, but if your nails are turning white all the time, it might be a good idea to talk to a doctor.
- Notes: Very short ChatGPT answer (59 tokens): short texts naturally have high TTR and hapax ratio, which the model reads as human; too little text for style evidence.

### 3. `hc3_0075698_38d1a983711d`
- source: hc3 | domain: finance | generator: chatgpt | tokens: 31 | P(AI) = 0.001 | also wrong in 6/6 other models
- looks like the other class on: human_phrase_rate=19.4 (human avg 15.4, AI avg 6.98); Hapax ratio=0.548 (human avg 0.441, AI avg 0.329); Type-token ratio=0.71 (human avg 0.602, AI avg 0.506)
> If the underlying stays below the strike price, the put option will not be exercised and will expire worthless. This means that the value of the put option will be zero.
- Notes: Shortest case (31 tokens): two plain sentences; TTR/hapax inflated by length and no AI phrases have room to appear.

### 4. `hc3_0069239_46a1a6c11bb7`
- source: hc3 | domain: open_qa | generator: chatgpt | tokens: 72 | P(AI) = 0.001 | also wrong in 6/6 other models
- looks like the other class on: Comma ratio=0 (human avg 0.00697, AI avg 0.00917); Hapax ratio=0.535 (human avg 0.441, AI avg 0.329); Stopword ratio=0.465 (human avg 0.374, AI avg 0.372)
> Chris Cornell was a musician and singer-songwriter who was best known as the lead vocalist and rhythm guitarist for the band Soundgarden. He was also a member of the supergroup Audioslave and had a successful solo career. Cornell was a pioneer of the grunge movement and was widely regarded as one of the best and most influential rock singers of his generation. He passed away in 2017 at the age of 52.
- Notes: Short factual biography with no commas and simple sentences; reads like an encyclopaedia snippet, which humans also write.

### 5. `hc3_0069438_81e80342fb0a`
- source: hc3 | domain: open_qa | generator: chatgpt | tokens: 40 | P(AI) = 0.002 | also wrong in 6/6 other models
- looks like the other class on: Hapax ratio=0.78 (human avg 0.441, AI avg 0.329); Type-token ratio=0.878 (human avg 0.602, AI avg 0.506); Uppercase ratio=0.0426 (human avg 0.019, AI avg 0.0153)
> Ray LaMontagne is an American singer-songwriter and musician who was born in Nashua, New Hampshire and currently lives in New England. He has been known to keep a low profile and has not publicly disclosed his exact place of residence.
- Notes: 40-token factual answer; proper nouns raise the uppercase ratio and the tiny length inflates TTR, both human-leaning signals.

### 6. `daigt_v2_0026302_5b1c60be22b0`
- source: daigt_v2 | domain: Community service | generator: mistral7binstruct_v2 | tokens: 434 | P(AI) = 0.003 | also wrong in 6/6 other models
- looks like the other class on: Sentence count=27 (human avg 12, AI avg 11.5); human_phrase_rate=18 (human avg 15.4, AI avg 6.98); Flesch reading ease=75.5 (human avg 62.7, AI avg 50.8)
> Dear, Manager  Have you ever had a dream job? I have always wanted to be a professional gamer. Gaming is so unique in so many ways, like the fact that you can create your own game and have such a large fan base growing ever years is incredible. I have been gaming ever since I turn five years old. Gaming is such an important part of my life because my dad gave me my first console to play on. This was really incredible to me because my parents did not have a lot of money at that time. I will fill in great if I get this job being a twitch streamer, because I had always wanted to become a professional gamer and with twitch i can do that. People can tune into my stream and watch me play. My strea...
- Notes: Mistral imitating a student cover letter: informal voice, spelling errors ('fill in great', 'ever years'), many short sentences and high readability.

### 7. `daigt_v2_0035488_be4575dbe595`
- source: daigt_v2 | domain: Seeking multiple opinions | generator: mistral7binstruct_v2 | tokens: 398 | P(AI) = 0.003 | also wrong in 6/6 other models
- looks like the other class on: human_phrase_rate=31.3 (human avg 15.4, AI avg 6.98); Burstiness (CV)=0.858 (human avg 0.443, AI avg 0.361); SMOG index=7.53 (human avg 11.2, AI avg 13.3)
> What is one type of job you would like to employ and why would you would you employ it? The one job I would employ would be a doctor. The one type of work I would employ would be a doctor because it has a lot of money and I want to help people.  First of all, the one type of job I would employ would be a doctor because it has a lot of money.  For example, there was a boy named Generic\_Name. Generic\_Name was in high school and he was in tenth grade. Generic\_Name wanted to be a doctor, but his parents didn't want him to be a doctor because they knew that doctors didn't have a lot of money. Generic\_Name also wanted to become rich so he could help his family. But Generic\_Name dreamed so lit...
- Notes: Mistral imitating a low-level student essay: heavy repetition, Generic_Name placeholders, very simple words (low SMOG) and high burstiness - all human-like by design.

### 8. `hc3_0009043_4f5fc1ca141d`
- source: hc3 | domain: reddit_eli5 | generator: chatgpt | tokens: 108 | P(AI) = 0.003 | also wrong in 6/6 other models
- looks like the other class on: Burstiness (CV)=0.722 (human avg 0.443, AI avg 0.361); Gunning fog=6.53 (human avg 11.9, AI avg 14); SMOG index=7.79 (human avg 11.2, AI avg 13.3)
> In mathematics, the symbol "..." means that the pattern or sequence of numbers continues indefinitely. For example, the fraction 0.999... is a way of writing the number 1. This is because 0.999... is equal to 1/3 + 1/3 + 1/3 + 1/3 + ..., and if you add up an infinite number of 1/3s, you will get the number 1. So, to answer your question, 1 = 0.999..., but 1 is not equal to 0.999. The three dots in 0.999... indicate that the pattern of 9s continues indefinitely, while the three dots are not present in 0.999, so the sequence of 9s ends after the first three digits.
- Notes: ChatGPT ELI5 answer in very simple language (low fog/SMOG) with uneven sentence lengths; its plain-explanation style sits inside the human range.

### 9. `hc3_0016487_6f21d552c0ce`
- source: hc3 | domain: reddit_eli5 | generator: chatgpt | tokens: 74 | P(AI) = 0.004 | also wrong in 6/6 other models
- looks like the other class on: human_phrase_rate=20.3 (human avg 15.4, AI avg 6.98); Type-token ratio=0.689 (human avg 0.602, AI avg 0.506); ai_phrase_rate=1.35 (human avg 4.35, AI avg 11.8)
> Gimli had no idea that Balin had been dead for so long because he had not been in Moria for a very long time. When the group of dwarves and hobbits entered Moria, they discovered that the dwarves who had previously lived there, including Balin, had all been killed in a battle many years earlier. Gimli was shocked and saddened to learn this news because he had not known that his friends had died.
- Notes: Short story-like answer about Tolkien characters, simple narrative words ('because', 'had') that are in the human phrase list; few AI connectives.

### 10. `daigt_v2_0029850_b93890605ad4`
- source: daigt_v2 | domain: Phones and driving | generator: llama_70b_v1 | tokens: 485 | P(AI) = 0.004 | also wrong in 6/6 other models
- looks like the other class on: Sentence count=35 (human avg 12, AI avg 11.5); Burstiness (CV)=0.599 (human avg 0.443, AI avg 0.361); ai_phrase_rate=4.18 (human avg 4.35, AI avg 11.8)
> Gun control is like super important rite now. Peoples be gettin shot up and its a real tragedy. I think we need stricter gun control laws or else ppl gonna keep dyin.  Firstly, we need to make sure that only good ppl have guns. Bad guys shouldn't have access to them. But like, how do we know who's good and who's bad? Its hard to tell sometimes. So we need stricter background checks and stuff to make sure ppl ain't gonna use guns for bad things.  Secondly, we need to limit the types of guns ppl can have. Like, why does anyone need an assault rifle? They just for killin and nothin else. We don't need that kind of thing in our communities. We should only allow handguns or somethin for self-defe...
- Notes: Llama-70B prompted to write like a careless teen ('rite', 'ppl', 'gonna'): slang and broken grammar defeat every style feature - a mimicry attack inside the training data.

## Shared patterns (summary for the report)

- False positives are almost all formal, explanatory or encyclopaedic human writing (ELI5 science answers, Wikipedia, finance, quoted regulations). The features measure register, and this register is shared with ChatGPT.
- Several false positives contain text the human did not write themselves (quotes from a source article or a regulation).
- False negatives split into two groups: very short HC3 answers (31-74 tokens), where length inflates TTR/hapax; and DAIGT generators prompted to imitate weak or casual students (slang, spelling errors, repetition).
- 9 of 10 false positives come from HC3, and every case except one is also wrong in 5-6 of the other 6 models, so these are limits of the features, not of one classifier.
