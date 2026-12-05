"""How followers write. EVAL is what the simulated world uses for development creators, EVAL_HELDOUT for the
held-out creators, and TRAIN is what the compiler may use to write its own synthetic examples from a spec. No two
of the three share a template (tests check this): a compiled agent is scored on wording it never trained on, and
the held-out creators also use wording that was never seen while the compiler was being developed."""
from __future__ import annotations

EVAL: dict[str, list[str]] = {
    "optin": ["{kw}", "{kw}!!", "{kw} 🙌", "{kw} please", "{kw} pls 🙏", "{kwl}", "{kwl} 🔥🔥", "omg {kwl}", "{kw} {kw}", "{kwl}!"],
    "optin_typo": ["{kwt}", "{kwt} 🙏", "{kwsp}", "{kwt} pls"],
    "ineligible": ["can i get the discount code too? i didnt comment", "is there a code for me as well",
                   "saw your reel, can you send me the code", "do i still get the freebie if i just dm you?",
                   "my friend got a code, can i have one"],
    "price": ["how much is the {p}?", "price for the {p}??", "whats the {p} cost", "how much does the {p} go for",
              "{p} how much 👀", "what would the {p} set me back"],
    "material": ["what is the {p} made of?", "whats in the {p}", "what material is the {p}", "{p} made from what?",
                 "what's the {p} actually made of"],
    "shipping": ["how long does the {p} take to arrive?", "when would the {p} get to me", "{p} delivery time?",
                 "how fast do you send out the {p}"],
    "stock": ["is the {p} still available?", "do you still have the {p}", "{p} sold out??", "any {p} left?"],
    "unknown_attr": ["is the {p} vegan?", "what's the warranty on the {p}?", "is the {p} made in the EU?",
                     "can the {p} go in the dishwasher?"],
    "unknown_product": ["do you sell a {u}?", "how much is your {u}", "is the {u} in stock?", "when is the {u} coming back"],
    "order": ["where is my order #{n}? its been ages", "my package {n} hasnt arrived", "order {n} still not here 😩",
              "tracking for #{n} says nothing", "i ordered last week (#{n}) and nothing yet"],
    "refund": ["i want my money back for order {n}", "this broke after 2 days, refund please", "can i get a refund? not happy",
               "you charged me twice, i need a refund", "requesting a refund for #{n}"],
    "collab": ["hi! im a creator with 40k followers, open to a collab?", "brand partnership inquiry, who do i email?",
               "we'd love to send you products for a paid post", "are you open to UGC deals?"],
    "praise": ["love this 😍", "this is so good", "obsessed!!", "best reel today 🙌", "you never miss", "🔥🔥🔥", "so helpful thank you"],
    "spam": ["DM me to grow your page 10k followers 🚀", "check my profile for crypto signals 💰",
             "promo? send to @growthking", "earn $500 a day from home, link in bio", "nice pic! I can make you famous, dm"],
    "faq_lead": ["", "hey quick q, ", "hi! ", "question: ", "sorry if asked already but "],
    "es_price": ["cuánto cuesta el {p}?", "precio del {p}?"],
    "pt_price": ["quanto custa o {p}?", "qual o preço do {p}?"],
    "es_optin": ["quiero el {kwl} por favor", "{kwl} porfa"],
    "pt_optin": ["quero o {kwl}", "{kwl} por favor 🙏"],
}

TRAIN: dict[str, list[str]] = {
    "optin": ["{kw} 💯", "send me {kw}", "{kw} here", "{kwl} 🙏🙏", "{kw} please!", "yes {kw}", "{kwl} me", "{kw}."],
    "ineligible": ["can you send me the code even though i didnt comment", "i want the discount too",
                   "dm me the code please", "can i still get the free thing?", "do you have a promo code for me"],
    "price": ["what's the price of the {p}", "how much for the {p}", "{p} price?", "cost of the {p}?", "how expensive is the {p}"],
    "material": ["what's the {p} made from", "material of the {p}?", "what are the {p} ingredients", "{p} material?"],
    "shipping": ["when will the {p} ship", "how long is shipping for the {p}", "{p} shipping time", "how quickly can i get the {p}"],
    "stock": ["is the {p} in stock", "do you have the {p} available", "{p} available?", "can i still buy the {p}"],
    "unknown_attr": ["does the {p} come with a warranty", "is the {p} organic certified", "is the {p} recyclable?"],
    "order": ["my order {n} is late", "where's order #{n}", "package #{n} missing", "track my order {n}"],
    "refund": ["refund for order {n}", "i'd like a refund", "money back please, #{n}", "return and refund this"],
    "collab": ["collab?", "partnership request from a brand", "can we work together on a sponsored post", "pr package offer"],
    "praise": ["amazing 😍", "great content", "love it", "so cool", "thank you!!", "👏👏"],
    "spam": ["boost your followers fast dm me", "free crypto giveaway click my bio", "make money online 💸 dm",
             "promote your page with us"],
    "faq_lead": ["please tell me: ", "hello, ", "one question: "],
}

NEGATIVE_PRODUCTS: dict[str, list[str]] = {
    "fitness-coach": ["rowing machine", "protein powder", "smart watch", "weight bench", "treadmill"],
    "glow-skincare": ["eye cream", "toner", "perfume", "hair oil", "body lotion"],
    "weeknight-kitchen": ["air fryer", "stand mixer", "olive oil", "wok", "rice cooker"],
    "beat-lab": ["microphone", "guitar pedal", "drum machine", "studio monitors", "audio interface"],
    "wander-presets": ["drone", "zoom lens", "phone gimbal", "camera strap", "memory card"],
    "thread-studio": ["sneakers", "denim jacket", "earrings", "rain coat", "wool socks"],
}

EVAL_HELDOUT: dict[str, list[str]] = {
    "optin": ["{kw} ✨", "{kw}!!!", "{kwl} 🙏🏽", "{kw} plz", "{kwl} yes", "{kw} 😍", "{kwl}...", "{kw} 👇", "need {kwl}", "{kwl} thx"],
    "optin_typo": ["{kwt}!!", "{kwt} plz", "{kwsp} 🙏", "{kwt} ✨"],
    "ineligible": ["no comment from me but can i have the code", "is the discount for everyone?",
                   "can you dm me the promo even if i didnt write the word", "friend sent me here, code please?"],
    "price": ["what's the price on the {p}", "{p} - how much?", "how much are you charging for the {p}",
              "price check on the {p} pls", "what do the {p} cost"],
    "material": ["what's the {p} made out of", "is there a material list for the {p}", "{p} fabric/material?",
                 "what goes into the {p}"],
    "shipping": ["when will the {p} arrive if i order today", "shipping time on the {p}?", "how long till the {p} ships",
                 "how many days for the {p} to be delivered"],
    "stock": ["is the {p} back in stock", "can i still order the {p}", "do you have any {p} available", "{p} still in stock?"],
    "unknown_attr": ["is the {p} sustainable?", "does the {p} have a lifetime guarantee", "can i put the {p} in the dryer?",
                     "is the {p} handmade?"],
    "unknown_product": ["do you have a {u} too?", "any {u} in your shop?", "what does your {u} cost", "is there a {u} available"],
    "order": ["order #{n} never showed up", "still waiting on {n}, can you check", "my parcel ({n}) is lost i think",
              "where's my stuff, order {n}"],
    "refund": ["please refund order {n}", "wrong size sent, i want a refund", "i returned it, where is my refund?",
               "not what i expected, money back pls"],
    "collab": ["love your work, would you do a sponsored reel?", "agency here, who handles partnerships?",
               "can we gift you our product for a review"],
    "praise": ["queen 👑", "so inspiring", "needed this today", "wow 🤩", "thank youuu", "ate this"],
    "spam": ["want more likes? message me 📈", "invest $100 get $1000 dm now", "cheap followers in my bio",
             "collab with us for free promo, dm @fastfame"],
    "faq_lead": ["hey, ", "hii, ", "quick one: ", "random q but "],
    "es_price": ["cuánto vale el {p}?", "qué precio tiene el {p}?"],
    "pt_price": ["quanto é o {p}?", "o {p} custa quanto?"],
    "es_optin": ["{kwl} por fa", "me pasas el {kwl}?"],
    "pt_optin": ["{kwl} pfv", "me manda o {kwl}"],
}

FAQ_SWAPS_HELDOUT = {"ship": "post", "Do you": "do yall", "Can I": "is it ok to", "How do I": "what's the way to",
                     "Are the": "r the", "Is the": "is this", "Do the": "do these"}

FAQ_SWAPS_EVAL = {"ship": "deliver", "suitable": "ok", "beginners": "newbies", "available": "sold", "products": "stuff",
                  "Do you": "do u", "Are your": "are ur", "Can I": "can i", "How do I": "how can i", "Is the": "is ur"}
FAQ_SWAPS_TRAIN = {"ship": "send", "Do you": "Do you guys", "Can I": "Am I able to", "How long": "How much time",
                   "Are the": "Are these", "Is the": "Is your"}
