"""Demo data for Munchzy.

Twenty-five fictional-but-believable Bengaluru restaurants, each with a full
menu, plus coupons, demo accounts, reviews and a handful of orders so the
owner dashboard and order history look alive on first run.

Everything is generated locally - no external API, no data downloads.  Dish
photos use Unsplash URLs with a local SVG fallback (see templates) so the app
still looks good offline.
"""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from utils import (
    DELIVERY_PARTNERS,
    delivery_fee_for,
    make_bill,
    now_str,
)

DEMO_PASSWORD = "Munchzy@123"

# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------

UNSPLASH = "https://images.unsplash.com/{photo}?auto=format&fit=crop&w=900&q=80"

RESTAURANT_IMAGES = {
    "biryani": UNSPLASH.format(photo="photo-1563379091339-03b21ab4a4f8"),
    "kebab": UNSPLASH.format(photo="photo-1529042410759-befb1204b468"),
    "udupi": UNSPLASH.format(photo="photo-1631452180519-c014fe946bc7"),
    "dosa": UNSPLASH.format(photo="photo-1589301760014-d929f3979dbc"),
    "chettinad": UNSPLASH.format(photo="photo-1585937421612-70a008356fbe"),
    "misal": UNSPLASH.format(photo="photo-1626132647523-66f5bf380027"),
    "vadapav": UNSPLASH.format(photo="photo-1606491956689-2ea866880c84"),
    "thali": UNSPLASH.format(photo="photo-1610057099443-fde8c4d50f91"),
    "punjabi": UNSPLASH.format(photo="photo-1596797038530-2c107229654b"),
    "gujarati": UNSPLASH.format(photo="photo-1626500155537-8ba1a3cc1b8a"),
    "rajasthani": UNSPLASH.format(photo="photo-1599487488170-d11ec9c172f0"),
    "mishti": UNSPLASH.format(photo="photo-1551024506-0bccd828d307"),
    "kolkata": UNSPLASH.format(photo="photo-1601050690117-94f5f6fa8bd7"),
    "chaat": UNSPLASH.format(photo="photo-1601050690597-df0568f70950"),
    "pavbhaji": UNSPLASH.format(photo="photo-1626132647523-66f5bf380027"),
    "rolls": UNSPLASH.format(photo="photo-1529042410759-befb1204b468"),
    "chinese": UNSPLASH.format(photo="photo-1585032226651-759b368d7246"),
    "dragon": UNSPLASH.format(photo="photo-1563245372-f21724e3856d"),
    "pizza": UNSPLASH.format(photo="photo-1513104890138-7c749659a591"),
    "burger": UNSPLASH.format(photo="photo-1568901346375-23c9450c58cd"),
    "cafe": UNSPLASH.format(photo="photo-1554118811-1e0d58224f24"),
    "waffle": UNSPLASH.format(photo="photo-1562376552-0d160a2f238d"),
    "icecream": UNSPLASH.format(photo="photo-1563805042-7684c019e1cb"),
    "healthy": UNSPLASH.format(photo="photo-1512621776951-a57141f2eefd"),
    "juice": UNSPLASH.format(photo="photo-1546173159-315724a31696"),
}

# Keyword -> Unsplash photo.  First match wins, so specific dishes go first.
DISH_IMAGE_RULES = [
    (("biryani", "pulao", "pulav"), "photo-1563379091339-03b21ab4a4f8"),
    (("dosa", "uttapam", "idli"), "photo-1631452180519-c014fe946bc7"),
    (("pizza",), "photo-1513104890138-7c749659a591"),
    (("burger",), "photo-1568901346375-23c9450c58cd"),
    (("noodle", "chowmein", "hakka", "ramen"), "photo-1585032226651-759b368d7246"),
    (("momo", "dumpling"), "photo-1563245372-f21724e3856d"),
    (("coffee", "latte", "cappuccino", "cold brew", "chai", "tea"), "photo-1509042239860-f550ce710b93"),
    (("cake", "cheesecake", "pastry", "tiramisu", "brownie"), "photo-1578985545062-69928b1d9587"),
    (("ice cream", "sundae", "sorbet", "gelato", "kulfi"), "photo-1563805042-7684c019e1cb"),
    (("waffle", "pancake"), "photo-1562376552-0d160a2f238d"),
    (("salad", "smoothie bowl", "quinoa bowl"), "photo-1512621776951-a57141f2eefd"),
    (("juice", "smoothie", "milkshake", "shake", "lassi", "mocktail", "lemonade"), "photo-1546173159-315724a31696"),
    (("kebab", "tikka", "seekh", "tangdi", "65"), "photo-1599487488170-d11ec9c172f0"),
    (("naan", "roti", "paratha", "kulcha", "bakery", "croissant", "bread"), "photo-1509440159596-0249088772ff"),
    (("thali",), "photo-1610057099443-fde8c4d50f91"),
    (("chaat", "samosa", "pakora", "vada", "pav bhaji", "misal", "poha"), "photo-1601050690117-94f5f6fa8bd7"),
    (("roll", "wrap", "shawarma"), "photo-1529042410759-befb1204b468"),
    (("fish", "prawn", "seafood"), "photo-1559847844-5315695dadae"),
    (("chicken", "murgh", "mangsho"), "photo-1532550907401-a500c9a57435"),
    (("paneer",), "photo-1606491956689-2ea866880c84"),
    (("rice", "bhaat", "bath"), "photo-1512058564366-18510be2db19"),
    (("pasta", "penne", "spaghetti", "lasagna"), "photo-1551183053-bf91a1d81141"),
    (("soup",), "photo-1547592180-85f173990554"),
    (("sandwich", "toast", "panini", "club"), "photo-1528735602780-2552fd46c7af"),
    (("momo", "manchurian", "chilli", "kung pao", "schezwan"), "photo-1585032226651-759b368d7246"),
    (("gulab", "halwa", "rasmalai", "rasgulla", "sandesh", "sweet", "jalebi", "shrikhand", "payasam"), "photo-1551024506-0bccd828d307"),
    (("curry", "masala", "makhani", "korma", "dal", "nihari", "salan"), "photo-1585937421612-70a008356fbe"),
    (("fries", "nachos", "corn", "onion rings"), "photo-1573080496219-bb080dd4f877"),
]
DISH_IMAGE_FALLBACK = "photo-1504674900247-0877df9cc836"


def image_for_dish(name: str) -> str:
    lowered = name.lower()
    for keywords, photo in DISH_IMAGE_RULES:
        if any(keyword in lowered for keyword in keywords):
            return UNSPLASH.format(photo=photo)
    return UNSPLASH.format(photo=DISH_IMAGE_FALLBACK)


# ---------------------------------------------------------------------------
# Menu builders
# ---------------------------------------------------------------------------


def d(name, description, category, is_veg, full, half=None):
    """One menu item. `half` present means the dish is sold Half + Full."""
    return {
        "name": name,
        "description": description,
        "category": category,
        "is_veg": 1 if is_veg else 0,
        "price_full": full,
        "price_half": half,
        "selling_type": "both" if half else "full",
        "image": image_for_dish(name),
        "is_recommended": 1 if category == "Recommended" else 0,
    }


def r(name, cuisines, area, rating, delivery_time, price_for_two, veg_type, image_key,
      offer, description, dishes, opening="10:00", closing="23:00", is_open=1,
      rating_count=500, address=None):
    return {
        "name": name,
        "cuisines": cuisines,
        "area": area,
        "city": "Bengaluru",
        "address": address or f"No. 14, {area} Main Road, Bengaluru",
        "rating": rating,
        "rating_count": rating_count,
        "delivery_time": delivery_time,
        "price_for_two": price_for_two,
        "opening_time": opening,
        "closing_time": closing,
        "veg_type": veg_type,
        "image": RESTAURANT_IMAGES[image_key],
        "offer": offer,
        "description": description,
        "is_open": is_open,
        "dishes": dishes,
    }


RESTAURANTS = [
    # 1 - the demo owner's restaurant -------------------------------------
    r(
        "Hyderabadi Biryani House", "Biryani, Mughlai, Kebabs", "Koramangala",
        4.5, 32, 450, "both", "biryani",
        "50% OFF up to ₹100",
        "A little Hyderabad in Koramangala. Dum-cooked biryanis, smoky kebabs and the kind of mirchi ka salan that makes you order extra parathas.",
        [
            d("Hyderabadi Chicken Dum Biryani", "Long-grain basmati layered with saffron, slow-cooked chicken and fried onions. Served with mirchi ka salan and raita.", "Recommended", 0, 349, 219),
            d("Mutton Dum Biryani", "Tender mutton, whole spices and a sealed handi. This one is for the serious biryani lover.", "Recommended", 0, 429, 269),
            d("Paneer Tikka Biryani", "Charred paneer tikka folded into fragrant biryani rice with mint and fried onions.", "Recommended", 1, 299, 189),
            d("Chicken 65", "Crispy boneless chicken tossed with curry leaves, garlic and a proper Guntur chilli kick.", "Starters", 0, 269),
            d("Mutton Shami Kebab", "Soft, pan-seared mutton kebabs with mint chutney and onions.", "Starters", 0, 249),
            d("Veg Shammi Kebab", "Melt-in-the-mouth kebab made with lentils, peas and warm spices.", "Starters", 1, 179),
            d("Butter Chicken", "Slow-cooked chicken in a silky tomato-butter gravy. Built for naan duty.", "Main Course", 0, 329, 199),
            d("Hyderabadi Korma", "Rich, saffron-scented mutton korma with cashew and fried onions.", "Main Course", 0, 319, 199),
            d("Dal Tadka", "Yellow dal finished with a sizzling ghee, garlic and red chilli tadka.", "Main Course", 1, 219, 149),
            d("Butter Naan", "Soft tandoori naan brushed with generous amounts of butter.", "Breads", 1, 69),
            d("Tandoori Roti", "Whole-wheat roti straight from the tandoor.", "Breads", 1, 39),
            d("Laccha Paratha", "Flaky, layered paratha with a little ghee on top.", "Breads", 1, 79),
            d("Hyderabadi Veg Pulao", "Fragrant rice with seasonal vegetables, whole spices and fried onions.", "Rice", 1, 259, 169),
            d("Jeera Rice", "Basmati rice tossed with cumin and ghee.", "Rice", 1, 179),
            d("Double Ka Meetha", "Hyderabadi bread pudding soaked in saffron milk and ghee.", "Desserts", 1, 149),
            d("Qubani Ka Meetha", "Apricot compote with cream - the classic finish to a biryani feast.", "Desserts", 1, 169),
            d("Sweet Lassi", "Thick curd lassi with a pinch of cardamom.", "Beverages", 1, 99),
            d("Masala Chai", "Strong, gingery chai brewed the long way.", "Beverages", 1, 59),
        ],
        opening="11:00", closing="23:30", rating_count=2480,
    ),

    # 2 -------------------------------------------------------------------
    r(
        "Lucknowi Kebab & Curry House", "Awadhi, Kebabs, Mughlai", "Frazer Town",
        4.4, 38, 550, "nonveg", "kebab",
        "Flat ₹125 OFF above ₹499",
        "Awadhi recipes from the lanes of old Lucknow - galouti kebabs, delicate kormas and biryani cooked with a lot of patience.",
        [
            d("Galouti Kebab", "Melt-in-mouth minced mutton kebabs served with warm ulte tawa paratha.", "Recommended", 0, 329),
            d("Lucknowi Mutton Biryani", "Delicate Awadhi biryani with tender mutton, kewra and saffron.", "Recommended", 0, 399, 249),
            d("Murgh Awadhi Korma", "Chicken simmered in a white cashew-yoghurt gravy with cardamom.", "Recommended", 0, 349, 219),
            d("Kakori Kebab", "The legendary soft seekh from Kakori, charred on the sigri.", "Recommended", 0, 349),
            d("Chicken Seekh Kebab", "Juicy minced chicken seekh with mint chutney.", "Starters", 0, 279, 179),
            d("Mutton Shami Kebab", "Pan-seared mutton and lentil kebabs with pickled onions.", "Starters", 0, 299),
            d("Nihari Gosht", "Overnight-cooked mutton shank stew, finished with ginger and green chilli.", "Main Course", 0, 389, 249),
            d("Chicken Changezi", "A fiery tomato-based chicken curry from old Delhi's bylanes.", "Main Course", 0, 329, 199),
            d("Dal Makhani", "Black lentils cooked low and slow with butter and cream.", "Main Course", 1, 249, 169),
            d("Sheermal", "Saffron-sweet flatbread - perfect with nihari.", "Breads", 1, 89),
            d("Ulte Tawa Paratha", "Soft, layered paratha cooked upside down on the tawa.", "Breads", 1, 79),
            d("Roomali Roti", "Handkerchief-thin roti, folded warm at the table.", "Breads", 1, 49),
            d("Awadhi Mutton Pulao", "Yakhni rice with mutton, whole spices and fried onions.", "Rice", 0, 349, 229),
            d("Shahi Tukda", "Fried bread in saffron rabri with pistachios.", "Desserts", 1, 169),
            d("Kulfi Falooda", "Dense kulfi with rose falooda and basil seeds.", "Desserts", 1, 149),
            d("Rose Sherbet", "Chilled rose and basil seed cooler.", "Beverages", 1, 99),
            d("Masala Chai", "Cardamom-forward chai in a kulhad.", "Beverages", 1, 59),
        ],
        opening="12:00", closing="23:45", rating_count=1320,
    ),

    # 3 -------------------------------------------------------------------
    r(
        "Udupi Tiffin Corner", "South Indian, Udupi, Breakfast", "Malleshwaram",
        4.6, 25, 250, "veg", "udupi",
        "Free filter coffee above ₹299",
        "A proper old-school Udupi tiffin room. Crisp dosas, soft idlis, ghee podi everything and filter coffee that could wake up the whole street.",
        [
            d("Masala Dosa", "Crisp golden dosa with spiced potato masala, coconut chutney and sambar.", "Recommended", 1, 149),
            d("Ghee Podi Dosa", "Dosa smeared with ghee and fiery gunpowder podi.", "Recommended", 1, 169),
            d("Idli Vada Combo", "Two soft idlis and a crunchy medu vada with chutney and sambar.", "Recommended", 1, 129),
            d("Medu Vada (2 pcs)", "Crispy urad dal doughnuts with a fluffy centre.", "Starters", 1, 99),
            d("Mysore Bonda", "Golden fried flour bondas with coconut chutney.", "Starters", 1, 109),
            d("Rava Idli", "Steamed semolina idlis with cashew and curry leaves.", "Starters", 1, 119),
            d("Bisi Bele Bath", "Karnataka's own one-pot rice, dal and vegetable comfort bowl.", "Main Course", 1, 159),
            d("Curd Rice", "Cool curd rice tempered with mustard, curry leaves and pomegranate.", "Main Course", 1, 139),
            d("Lemon Rice", "Tangy turmeric rice with peanuts and fresh curry leaves.", "Main Course", 1, 129),
            d("Tomato Bath", "Spiced tomato rice with a gentle ghee finish.", "Main Course", 1, 149),
            d("Neer Dosa", "Feather-light rice crepes from the coast.", "Breads", 1, 119),
            d("Ragi Roti", "Nutty finger-millet roti served with chutney.", "Breads", 1, 89),
            d("Ghee Rice", "Short-grain rice with ghee, cashews and fried onions.", "Rice", 1, 149),
            d("Veg Pulao", "Mildly spiced pulao with beans, carrots and peas.", "Rice", 1, 169),
            d("Rava Kesari", "Saffron semolina halwa with ghee and cashews.", "Desserts", 1, 99),
            d("Payasam", "Slow-cooked vermicelli kheer with cardamom.", "Desserts", 1, 119),
            d("Filter Coffee", "Strong decoction, hot milk, frothy finish. The real deal.", "Beverages", 1, 59),
            d("Badam Milk", "Chilled almond milk with saffron.", "Beverages", 1, 89),
            d("Fresh Lime Soda", "Sweet, salted or mixed - your call.", "Beverages", 1, 79),
        ],
        opening="07:00", closing="22:00", rating_count=3180,
    ),

    # 4 -------------------------------------------------------------------
    r(
        "Dosa Junction", "South Indian, Dosa, Beverages", "Indiranagar",
        4.3, 28, 300, "veg", "dosa",
        "20% OFF up to ₹75",
        "Every kind of dosa under one roof - from a classic set dosa to a cheese burst monster. Batter ground fresh every morning.",
        [
            d("Butter Masala Dosa", "Extra crisp dosa, buttered twice, with potato masala.", "Recommended", 1, 179),
            d("Cheese Burst Dosa", "A gooey cheese pull inside a crisp dosa. Yes, really.", "Recommended", 1, 199),
            d("Podi Idli", "Mini idlis tossed in ghee and gunpowder podi.", "Recommended", 1, 129),
            d("Mini Idli Sambar", "Bite-sized idlis soaking in hot sambar.", "Starters", 1, 119),
            d("Onion Pakora", "Crunchy onion fritters with a cup of chai.", "Starters", 1, 109),
            d("Goli Baje", "Mangalorean maida bondas with coconut chutney.", "Starters", 1, 119),
            d("Set Dosa", "Three soft, spongy dosas with veg saagu.", "Main Course", 1, 149),
            d("Ragi Masala Dosa", "Finger millet dosa with a spiced potato filling.", "Main Course", 1, 169),
            d("Paneer Bhurji Dosa", "Crisp dosa stuffed with masala paneer bhurji.", "Main Course", 1, 199),
            d("Open Butter Dosa", "Open-faced dosa with butter, chutney and potato.", "Main Course", 1, 159),
            d("Curd Rice", "Comforting curd rice with a mustard tempering.", "Rice", 1, 139),
            d("Veg Fried Rice", "Wok-tossed rice with crunchy vegetables.", "Rice", 1, 179),
            d("Rava Kesari", "Warm semolina halwa with cashews.", "Desserts", 1, 99),
            d("Mysore Pak", "Ghee-rich Mysore pak, cut thick.", "Desserts", 1, 89),
            d("Filter Coffee", "Frothy, strong and served in a steel tumbler.", "Beverages", 1, 59),
            d("Rose Milk", "Chilled rose milk with sabja seeds.", "Beverages", 1, 99),
            d("Tender Coconut Water", "Fresh and naturally sweet.", "Beverages", 1, 69),
        ],
        opening="08:00", closing="22:30", rating_count=1760,
    ),

    # 5 -------------------------------------------------------------------
    r(
        "Chettinad Spice Kitchen", "Chettinad, Tamil, Biryani", "HSR Layout",
        4.2, 40, 500, "both", "chettinad",
        "20% OFF up to ₹100",
        "Bold, peppery Chettinad cooking with freshly roasted masalas. The kind of food that makes your eyes water in the best way.",
        [
            d("Chettinad Chicken Biryani", "Seeraga samba rice with chicken and a fiery Chettinad masala.", "Recommended", 0, 359, 229),
            d("Mutton Pepper Fry", "Mutton tossed in black pepper, curry leaves and coconut oil.", "Recommended", 0, 389),
            d("Chettinad Veg Meals", "Rice, sambar, rasam, poriyal, kootu, appalam and curd.", "Recommended", 1, 249),
            d("Chicken 65", "The Tamil Nadu classic - crisp, red and seriously addictive.", "Recommended", 0, 269),
            d("Paneer Pepper Fry", "Paneer cubes tossed with crushed pepper and curry leaves.", "Starters", 1, 249),
            d("Nethili Fish Fry", "Crisp anchovies with a chilli-coconut crust.", "Starters", 0, 319),
            d("Kola Urundai", "Spiced mutton meatballs, fried till deep brown.", "Starters", 0, 279),
            d("Chettinad Chicken Curry", "Chicken in a dark, roasted coconut and pepper masala.", "Main Course", 0, 329, 209),
            d("Mutton Sukka", "Dry-roasted mutton with shallots and black pepper.", "Main Course", 0, 379, 239),
            d("Ennai Kathirikai", "Baby brinjal cooked in a tangy sesame-peanut masala.", "Main Course", 1, 219),
            d("Appam", "Lacy fermented rice pancake with soft centre.", "Breads", 1, 39),
            d("Malabar Parotta", "Flaky layered parotta, best torn by hand.", "Breads", 1, 45),
            d("Idiyappam", "Steamed rice string hoppers.", "Breads", 1, 49),
            d("Ghee Rice", "Fragrant ghee rice with fried onions.", "Rice", 1, 179),
            d("Coconut Rice", "Rice tossed with fresh coconut and curry leaves.", "Rice", 1, 169),
            d("Ada Pradhaman", "Kerala-style ada payasam with jaggery and coconut milk.", "Desserts", 1, 149),
            d("Kavuni Arisi", "Sweet black rice pudding with coconut.", "Desserts", 1, 129),
            d("Buttermilk", "Spiced buttermilk with curry leaves and ginger.", "Beverages", 1, 69),
            d("Nannari Sorbet", "Chilled nannari root sherbet - a summer must.", "Beverages", 1, 89),
        ],
        opening="11:30", closing="23:00", rating_count=980,
    ),

    # 6 -------------------------------------------------------------------
    r(
        "Mumbai Misal House", "Maharashtrian, Street Food, Misal", "BTM Layout",
        4.4, 30, 280, "veg", "misal",
        "20% OFF up to ₹75",
        "Fiery Kolhapuri misal, buttery vada pav and kanda poha - Mumbai street food without the train journey.",
        [
            d("Kolhapuri Misal Pav", "Sprouted moth beans in a fiery kat masala, topped with farsan, onions and lemon.", "Recommended", 1, 179),
            d("Butter Vada Pav", "Batata vada in a soft pav with dry garlic chutney and a butter swipe.", "Recommended", 1, 79),
            d("Kanda Poha", "Fluffy flattened rice with onions, peanuts and lemon.", "Recommended", 1, 99),
            d("Sabudana Khichdi", "Sago pearls with peanuts, cumin and a hint of green chilli.", "Recommended", 1, 129),
            d("Batata Vada", "Crisp gram-flour-coated potato dumpling with chutney.", "Starters", 1, 69),
            d("Aloo Bhaji", "Soft potato curry with a Maharashtrian goda masala.", "Starters", 1, 89),
            d("Kothimbir Vadi", "Steamed coriander and gram flour cakes, pan-fried.", "Starters", 1, 109),
            d("Misal Thali", "A full misal spread with pav, onions, farsan and buttermilk.", "Main Course", 1, 229),
            d("Usal Pav", "Sprouted bean curry with soft pav.", "Main Course", 1, 159),
            d("Zunka Bhakar", "Jowar roti with a rustic gram flour zunka.", "Main Course", 1, 149),
            d("Pithla Bhakri", "Comforting gram flour curry with a jowar bhakri.", "Main Course", 1, 159),
            d("Bhakri", "Hand-patted jowar flatbread.", "Breads", 1, 35),
            d("Pav", "Freshly baked soft pav.", "Breads", 1, 20),
            d("Masale Bhaat", "Spiced Maharashtrian rice with vegetables and goda masala.", "Rice", 1, 149),
            d("Puran Poli", "Sweet jaggery and chana dal stuffed flatbread with ghee.", "Desserts", 1, 99),
            d("Shrikhand", "Saffron-cardamom hung curd dessert.", "Desserts", 1, 89),
            d("Kokum Sherbet", "Cooling kokum cooler with a salty-sweet edge.", "Beverages", 1, 79),
            d("Cutting Chai", "Half a glass of very strong, very sweet chai.", "Beverages", 1, 39),
        ],
        opening="09:00", closing="22:30", rating_count=1540,
    ),

    # 7 -------------------------------------------------------------------
    r(
        "Vada Pav Adda", "Street Food, Maharashtrian, Snacks", "Jayanagar",
        4.1, 20, 180, "veg", "vadapav",
        "Flat ₹20 OFF above ₹149",
        "A tiny vada pav counter with a big personality. Fast, cheap and unapologetically buttery.",
        [
            d("Classic Vada Pav", "Hot batata vada, garlic chutney and green chutney in a soft pav.", "Recommended", 1, 49),
            d("Cheese Vada Pav", "The classic with a melty cheese slice and extra chutney.", "Recommended", 1, 89),
            d("Samosa Pav", "Crushed samosa in a pav with chutney and onion.", "Recommended", 1, 59),
            d("Cutting Chai", "Strong chai in a small glass, for the roadside experience.", "Beverages", 1, 35),
            d("Samosa (2 pcs)", "Crisp potato samosas with tamarind chutney.", "Starters", 1, 49),
            d("Onion Pakora", "Besan-coated onion fritters, fried to order.", "Starters", 1, 69),
            d("Paneer Pakora", "Paneer chunks in a spiced gram flour batter.", "Starters", 1, 99),
            d("Misal Pav", "A quick misal bowl with farsan and pav.", "Main Course", 1, 119),
            d("Pav Bhaji", "Buttery mashed vegetable bhaji with two pavs.", "Main Course", 1, 129),
            d("Cheese Pav Bhaji", "Pav bhaji with a generous cheese blanket.", "Main Course", 1, 169),
            d("Masala Pav", "Pav stuffed with a tangy masala and griddled.", "Main Course", 1, 89),
            d("Extra Pav", "One more soft pav for mopping up.", "Breads", 1, 15),
            d("Extra Bhaji", "A top-up of hot pav bhaji.", "Breads", 1, 49),
            d("Gulab Jamun (2 pcs)", "Warm gulab jamuns in sugar syrup.", "Desserts", 1, 69),
            d("Rabri", "Chilled, reduced milk with cardamom.", "Desserts", 1, 79),
            d("Cold Coffee", "Frothy cold coffee in a tall glass.", "Beverages", 1, 89),
            d("Fresh Lime Soda", "Fizzy lime cooler.", "Beverages", 1, 59),
        ],
        opening="08:00", closing="23:00", rating_count=860,
    ),

    # 8 -------------------------------------------------------------------
    r(
        "Aai's Marathi Thali", "Maharashtrian, Thali, Home Food", "Rajajinagar",
        4.5, 35, 350, "both", "thali",
        "Flat ₹50 OFF above ₹299",
        "Ghar ka khaana, the Marathi way. Unlimited veg thalis, fiery Kolhapuri chicken and bhakris made fresh every hour.",
        [
            d("Aai's Special Veg Thali", "Two sabzis, dal, rice, chapati, bhakri, salad, pickle and shrikhand.", "Recommended", 1, 279),
            d("Chicken Kolhapuri Thali", "Spicy Kolhapuri chicken with rice, bhakri, solkadhi and salad.", "Recommended", 0, 349),
            d("Puran Poli Thali", "Festive puran poli with amti, rice and ghee.", "Recommended", 1, 299),
            d("Mutton Sukka Thali", "Dry-roasted mutton with bhakri, rice and solkadhi.", "Recommended", 0, 399),
            d("Aluchi Vadi", "Crisp colocasia leaf rolls with a sesame coating.", "Starters", 1, 99),
            d("Kanda Bhaji", "Onion fritters with a hot cup of chai.", "Starters", 1, 89),
            d("Chicken Kheema Vada", "Spiced minced chicken vadas, fried golden.", "Starters", 0, 149),
            d("Pithla Bhakri", "Rustic gram flour pithla with a jowar bhakri.", "Main Course", 1, 169),
            d("Chicken Rassa", "Thin, fiery chicken gravy - perfect with bhakri.", "Main Course", 0, 279, 179),
            d("Mutton Rassa", "Slow-cooked mutton in a Kolhapuri-style rassa.", "Main Course", 0, 329, 199),
            d("Vangi Bath", "Tangy brinjal rice with a house masala.", "Main Course", 1, 159),
            d("Jowar Bhakri", "Hand-patted jowar flatbread.", "Breads", 1, 39),
            d("Chapati", "Soft whole-wheat chapati.", "Breads", 1, 25),
            d("Tandoori Roti", "Whole-wheat roti from the tandoor.", "Breads", 1, 35),
            d("Masale Bhaat", "Maharashtrian spiced rice with vegetables.", "Rice", 1, 149),
            d("Indrayani Rice", "Aromatic steamed rice.", "Rice", 1, 129),
            d("Shrikhand", "Saffron hung-curd dessert.", "Desserts", 1, 89),
            d("Gulab Jamun", "Two warm gulab jamuns.", "Desserts", 1, 79),
            d("Solkadhi", "Kokum and coconut milk digestive.", "Beverages", 1, 79),
            d("Taak", "Spiced buttermilk with curry leaves.", "Beverages", 1, 59),
            d("Masala Chai", "Ginger-cardamom chai.", "Beverages", 1, 39),
        ],
        opening="11:00", closing="22:30", rating_count=1120,
    ),
    # 9 -------------------------------------------------------------------
    r(
        "Punjab Da Dhaba", "Punjabi, North Indian, Tandoor", "Whitefield",
        4.4, 42, 600, "both", "punjabi",
        "50% OFF up to ₹150",
        "Big-hearted Punjabi food: butter chicken that stains your fingers, dal makhani simmered overnight and naans straight off the tandoor.",
        [
            d("Butter Chicken", "The dhaba classic - tandoori chicken in a velvety tomato-butter gravy.", "Recommended", 0, 379, 249),
            d("Dal Makhani", "Black lentils simmered overnight with butter, cream and a lot of love.", "Recommended", 1, 269, 179),
            d("Amritsari Kulcha", "Stuffed crisp kulcha with chole, onions and mint chutney.", "Recommended", 1, 99),
            d("Tandoori Chicken", "Half or full chicken marinated in yoghurt and spices, charred in the tandoor.", "Recommended", 0, 519, 299),
            d("Amritsari Fish Fry", "Ajwain-scented gram flour fish fry with lemon.", "Starters", 0, 349),
            d("Paneer Tikka", "Smoky paneer and capsicum skewers with mint chutney.", "Starters", 1, 299, 189),
            d("Chicken Tikka", "Boneless chicken tikka with charred edges.", "Starters", 0, 319, 199),
            d("Hara Bhara Kebab", "Spinach and pea patties, pan-seared and light.", "Starters", 1, 249),
            d("Kadhai Paneer", "Paneer and peppers in a freshly pounded kadhai masala.", "Main Course", 1, 289, 189),
            d("Shahi Paneer", "Paneer in a royal cashew-tomato gravy.", "Main Course", 1, 299),
            d("Rogan Josh", "Kashmiri-style mutton curry with fennel and dried ginger.", "Main Course", 0, 399, 259),
            d("Sarson Ka Saag", "Slow-cooked mustard greens finished with white butter.", "Main Course", 1, 249),
            d("Butter Naan", "Soft naan with a proper butter brush.", "Breads", 1, 69),
            d("Garlic Naan", "Naan loaded with garlic and coriander.", "Breads", 1, 89),
            d("Laccha Paratha", "Flaky multi-layered paratha.", "Breads", 1, 79),
            d("Tandoori Roti", "Whole-wheat tandoori roti.", "Breads", 1, 39),
            d("Jeera Rice", "Basmati rice with cumin and ghee.", "Rice", 1, 179),
            d("Veg Biryani", "Mildly spiced vegetable biryani with raita.", "Rice", 1, 269, 179),
            d("Gajar Ka Halwa", "Carrot halwa with ghee, khoya and almonds.", "Desserts", 1, 149),
            d("Sweet Lassi", "Thick, chilled Punjabi lassi.", "Beverages", 1, 99),
            d("Masala Chaas", "Spiced buttermilk with roasted cumin.", "Beverages", 1, 79),
            d("Jal Jeera", "Tangy, cooling jal jeera cooler.", "Beverages", 1, 69),
        ],
        opening="11:30", closing="23:30", rating_count=2050,
    ),

    # 10 ------------------------------------------------------------------
    r(
        "Gujarati Thali Ghar", "Gujarati, Thali, Rajasthani", "Jayanagar",
        4.6, 38, 400, "veg", "gujarati",
        "Flat ₹75 OFF above ₹399",
        "A generous Gujarati thali with rotating sabzis, fresh theplas and a sweet something at the end. Come hungry.",
        [
            d("Gujarati Thali", "Dal, kadhi, three sabzis, rotli, puri, rice, farsan, salad, chaas and shrikhand.", "Recommended", 1, 349),
            d("Kathiyawadi Thali", "Spicier Kathiyawadi spread with bajra rotla, ringan no olo and lasaniya bataka.", "Recommended", 1, 369),
            d("Undhiyu with Puri", "Winter vegetables slow-cooked with muthiya and served with puris.", "Recommended", 1, 249),
            d("Dhokla Plate", "Soft, spongy khaman dhokla with green chutney and sev.", "Recommended", 1, 99),
            d("Khandvi", "Silky gram flour rolls with mustard tempering and coconut.", "Starters", 1, 99),
            d("Patra", "Steamed colocasia leaf rolls with tamarind and sesame.", "Starters", 1, 109),
            d("Fafda Jalebi", "Crisp fafda, soft jalebi and a papaya sambharo.", "Starters", 1, 129),
            d("Sev Khamani", "Crumbly khaman with sev, pomegranate and lemon.", "Starters", 1, 119),
            d("Sev Tameta Nu Shaak", "Tangy tomato and sev curry - a Gujarati staple.", "Main Course", 1, 179),
            d("Gujarati Kadhi", "Sweet-sour yoghurt kadhi with pakoras.", "Main Course", 1, 149),
            d("Undhiyu", "The classic mixed winter vegetable dish with muthiya.", "Main Course", 1, 229),
            d("Ringan no Olo", "Smoky roasted brinjal mash with onions and coriander.", "Main Course", 1, 189),
            d("Bajra Rotla", "Millet flatbread served hot with ghee.", "Breads", 1, 39),
            d("Thepla", "Fenugreek thepla, great with chundo.", "Breads", 1, 35),
            d("Puri (4 pcs)", "Small crisp puris.", "Breads", 1, 49),
            d("Khichdi", "Moong dal and rice khichdi with ghee.", "Rice", 1, 149),
            d("Gujarati Pulao", "Sweet-savoury rice with peas and cashews.", "Rice", 1, 169),
            d("Shrikhand", "Creamy saffron shrikhand.", "Desserts", 1, 89),
            d("Basundi", "Reduced milk with cardamom and nuts.", "Desserts", 1, 99),
            d("Gulab Jamun", "Two soft jamuns in warm syrup.", "Desserts", 1, 79),
            d("Chaas", "Cumin-spiced buttermilk.", "Beverages", 1, 59),
            d("Sugarcane Juice", "Fresh-pressed sugarcane with lime and ginger.", "Beverages", 1, 79),
            d("Masala Chai", "Gujarati-style masala chai.", "Beverages", 1, 39),
        ],
        opening="11:00", closing="22:30", rating_count=1890,
    ),

    # 11 ------------------------------------------------------------------
    r(
        "Rajwadi Rajasthan Thali", "Rajasthani, North Indian, Thali", "Basavanagudi",
        4.3, 40, 450, "veg", "rajasthani",
        "20% OFF up to ₹100",
        "Marwar on a plate - dal baati churma, gatte, ker sangri and ghewar. Hearty, ghee-laden and proudly vegetarian.",
        [
            d("Royal Rajasthani Thali", "Dal baati churma, gatte, ker sangri, roti, rice, salad and malpua.", "Recommended", 1, 399),
            d("Dal Baati Churma", "Three baked baatis with panchmel dal and sweet churma.", "Recommended", 1, 249),
            d("Gatte Ki Sabzi", "Steamed gram flour rolls in a spiced yoghurt gravy.", "Recommended", 1, 229),
            d("Pyaaz Kachori", "Flaky kachori with a spiced onion filling.", "Recommended", 1, 79),
            d("Mirchi Vada", "Big green chilli fritters with potato filling.", "Starters", 1, 79),
            d("Paneer Tikka", "Chargrilled paneer with peppers and mint chutney.", "Starters", 1, 249),
            d("Papad Ki Sabzi", "Papad simmered in a tangy tomato-yoghurt gravy.", "Main Course", 1, 179),
            d("Gatte Ka Pulao", "Fragrant rice with gatte and whole spices.", "Main Course", 1, 229),
            d("Ker Sangri", "Desert beans and berries cooked the traditional way.", "Main Course", 1, 219),
            d("Besan Chilla", "Savoury gram flour pancakes with chutney.", "Breads", 1, 79),
            d("Bajra Roti", "Millet roti with white butter.", "Breads", 1, 35),
            d("Missi Roti", "Chickpea flour roti with ajwain.", "Breads", 1, 45),
            d("Jeera Rice", "Basmati rice with cumin.", "Rice", 1, 149),
            d("Khichdi", "Moong dal khichdi with ghee.", "Rice", 1, 139),
            d("Ghewar", "Rajasthani honeycomb sweet with rabri.", "Desserts", 1, 149),
            d("Malpua", "Syrupy malpua with pistachio.", "Desserts", 1, 129),
            d("Makhaniya Lassi", "Thick saffron lassi with malai.", "Beverages", 1, 99),
            d("Masala Chaas", "Cumin and mint buttermilk.", "Beverages", 1, 59),
            d("Jal Jeera", "Tangy roasted cumin cooler.", "Beverages", 1, 59),
        ],
        opening="11:30", closing="22:00", is_open=0, rating_count=1420,
    ),

    # 12 ------------------------------------------------------------------
    r(
        "Mishti & More", "Bengali Sweets, Desserts, Bakery", "Indiranagar",
        4.7, 30, 350, "veg", "mishti",
        "Flat ₹50 OFF above ₹249",
        "Nolen gur sandesh, baked cheesecakes and everything in between. A sweet tooth's very happy place.",
        [
            d("Bengali Sweets Box (6)", "A curated box of rosogolla, sandesh and mishti doi.", "Recommended", 1, 249),
            d("Rosogolla (4 pcs)", "Soft, syrup-soaked rosogollas made with fresh chhena.", "Recommended", 1, 129),
            d("Nolen Gur Sandesh", "Winter date-palm jaggery sandesh - seasonal and special.", "Recommended", 1, 179),
            d("Mishti Doi", "Caramelised sweet yoghurt set in a clay pot.", "Recommended", 1, 99),
            d("Nimki", "Crisp, salty Bengali snack mix.", "Starters", 1, 79),
            d("Telebhaja Platter", "Assorted Bengali fritters with a sprinkle of rock salt.", "Starters", 1, 129),
            d("Aloo Chop", "Breaded potato fritters with tamarind chutney.", "Starters", 1, 89),
            d("Cholar Dal", "Bengali chana dal with coconut and raisins.", "Main Course", 1, 149),
            d("Luchi Aloo Dum", "Four fluffy luchis with spicy baby potato curry.", "Main Course", 1, 179),
            d("Luchi (4 pcs)", "Feather-light Bengali fried bread.", "Breads", 1, 59),
            d("Basanti Pulao", "Sweet yellow pulao with cashews and raisins.", "Rice", 1, 169),
            d("Baked Cheesecake", "Creamy baked cheesecake on a biscuit base.", "Desserts", 1, 199),
            d("Chocolate Truffle Slice", "Rich chocolate truffle cake slice.", "Desserts", 1, 189),
            d("Red Velvet Pastry", "Classic red velvet with cream cheese frosting.", "Desserts", 1, 169),
            d("Mango Mousse", "Airy mango mousse in a cup.", "Desserts", 1, 149),
            d("Darjeeling First Flush", "Delicate first-flush Darjeeling tea.", "Beverages", 1, 99),
            d("Cold Coffee", "Creamy cold coffee with a cocoa dusting.", "Beverages", 1, 129),
            d("Rose Sharbat", "Chilled rose and basil sherbet.", "Beverages", 1, 79),
        ],
        opening="09:00", closing="22:30", rating_count=2140,
    ),

    # 13 ------------------------------------------------------------------
    r(
        "Kolkata Cabin", "Bengali, Rolls, Mughlai", "Koramangala",
        4.2, 36, 400, "both", "kolkata",
        "Flat ₹100 OFF above ₹399",
        "A cosy Kolkata-style cabin serving kathi rolls, kosha mangsho and biryani with a generous dose of mustard oil.",
        [
            d("Chicken Kathi Roll", "Flaky paratha roll with spiced chicken, onions and a squeeze of lime.", "Recommended", 0, 169),
            d("Mutton Kosha Mangsho", "Slow-cooked mutton in a dark, deeply spiced gravy.", "Recommended", 0, 329, 219),
            d("Kolkata Chicken Biryani", "Fragrant biryani with potato, egg and chicken, Kolkata style.", "Recommended", 0, 299, 199),
            d("Fish Fry with Kasundi", "Crumb-fried fish fillet with mustard sauce.", "Recommended", 0, 249),
            d("Mutton Ghugni", "Mutton and yellow pea curry, a Kolkata street classic.", "Starters", 0, 149),
            d("Fish Finger", "Crisp fish fingers with tartare sauce.", "Starters", 0, 199),
            d("Chicken Cutlet", "Breadcrumbed chicken cutlet with kasundi.", "Starters", 0, 149),
            d("Egg Devil", "Boiled egg wrapped in spiced mince and fried.", "Starters", 0, 99),
            d("Chicken Chaap", "Rich, slow-cooked chicken chaap with a poppy seed gravy.", "Main Course", 0, 279),
            d("Paneer Kathi Roll", "Paneer tikka roll with onions, chutney and lime.", "Main Course", 1, 149),
            d("Luchi (4 pcs)", "Fluffy Bengali luchi.", "Breads", 1, 59),
            d("Radhaballabhi", "Stuffed dal puri, best with aloo dum.", "Breads", 1, 79),
            d("Basanti Pulao", "Sweet saffron pulao with nuts.", "Rice", 1, 179),
            d("Kolkata Mutton Biryani", "Mutton biryani with the signature potato and egg.", "Rice", 0, 349, 229),
            d("Mishti Doi", "Sweet set yoghurt in a clay pot.", "Desserts", 1, 99),
            d("Rosogolla", "Soft chhena rosogollas.", "Desserts", 1, 89),
            d("Sandesh", "Delicate Bengali sandesh.", "Desserts", 1, 99),
            d("Gondhoraj Lemonade", "Kaffir lime cooler, very Bengali.", "Beverages", 1, 99),
            d("Masala Chai", "Strong chai with cardamom.", "Beverages", 1, 49),
        ],
        opening="12:00", closing="23:00", is_open=0, rating_count=990,
    ),

    # 14 ------------------------------------------------------------------
    r(
        "Chaat Gali", "Street Food, Chaat, North Indian", "Jayanagar",
        4.0, 25, 250, "veg", "chaat",
        "20% OFF up to ₹60",
        "Tangy, crunchy, spicy chaat assembled fresh in front of you. A little chaat gali in Jayanagar.",
        [
            d("Dahi Puri", "Crisp puris stuffed with potato, chutneys and cool curd.", "Recommended", 1, 89),
            d("Pani Puri", "Six crisp puris with spicy-tangy pani.", "Recommended", 1, 69),
            d("Papdi Chaat", "Papdi, chole, curd, chutneys and sev - every texture at once.", "Recommended", 1, 99),
            d("Aloo Tikki Chaat", "Griddled potato tikki with chole, curd and chutneys.", "Recommended", 1, 109),
            d("Samosa Chaat", "Crushed samosa with chole, curd, sev and onions.", "Starters", 1, 99),
            d("Bhel Puri", "Puffed rice, sev, onions and tamarind - light and loud.", "Starters", 1, 89),
            d("Sev Puri", "Papdi topped with chutneys, onions and a mountain of sev.", "Starters", 1, 79),
            d("Ragda Pattice", "Potato patties in white pea ragda with chutney.", "Starters", 1, 119),
            d("Chole Bhature", "Fluffy bhature with a spicy chole.", "Main Course", 1, 179),
            d("Raj Kachori", "Grand stuffed kachori with curd, chutneys and pomegranate.", "Main Course", 1, 129),
            d("Dahi Bhalla", "Soft urad dal bhallas in sweet curd with chutney.", "Main Course", 1, 99),
            d("Bhature (2 pcs)", "Two fluffy fried bhature.", "Breads", 1, 49),
            d("Kulcha", "Stuffed Amritsari kulcha.", "Breads", 1, 59),
            d("Kulfi Falooda", "Kulfi with rose falooda and nuts.", "Desserts", 1, 129),
            d("Gulab Jamun", "Two warm gulab jamuns.", "Desserts", 1, 79),
            d("Sweet Lassi", "Thick sweet lassi.", "Beverages", 1, 89),
            d("Masala Lemonade", "Lemonade with roasted cumin and mint.", "Beverages", 1, 59),
            d("Jal Jeera", "Tangy jeera water.", "Beverages", 1, 49),
        ],
        opening="11:00", closing="22:30", rating_count=740,
    ),

    # 15 ------------------------------------------------------------------
    r(
        "Pav Bhaji Express", "Street Food, Maharashtrian, Fast Food", "Marathahalli",
        4.2, 27, 300, "veg", "pavbhaji",
        "Free masala buttermilk above ₹299",
        "Butter-forward pav bhaji, tawa pulao and cheese-loaded everything. Made for hungry evenings.",
        [
            d("Special Butter Pav Bhaji", "Mashed vegetables on a hot tawa with a butter mountain and two pavs.", "Recommended", 1, 149),
            d("Cheese Pav Bhaji", "The special bhaji with a thick layer of melted cheese.", "Recommended", 1, 189),
            d("Paneer Pav Bhaji", "Pav bhaji topped with grated paneer and coriander.", "Recommended", 1, 179),
            d("Tawa Pulao", "Mumbai-style tawa pulao with pav bhaji masala.", "Recommended", 1, 149),
            d("Masala Pav", "Pav stuffed with a fiery masala and griddled in butter.", "Starters", 1, 99),
            d("Vada Pav", "Classic Mumbai vada pav with chutneys.", "Starters", 1, 59),
            d("Samosa", "One crisp potato samosa with chutney.", "Starters", 1, 49),
            d("French Fries", "Golden fries with peri peri dust.", "Starters", 1, 99),
            d("Jain Pav Bhaji", "No onion, no garlic, all flavour.", "Main Course", 1, 139),
            d("Kolhapuri Pav Bhaji", "Extra spicy pav bhaji with a Kolhapuri kick.", "Main Course", 1, 169),
            d("Misal Pav", "Sprouted bean misal with farsan and pav.", "Main Course", 1, 139),
            d("Extra Pav", "Two soft pavs.", "Breads", 1, 20),
            d("Cheese Garlic Bread", "Garlic bread with a cheese pull.", "Breads", 1, 129),
            d("Steamed Rice", "Simple steamed rice.", "Rice", 1, 89),
            d("Curd Rice", "Cooling curd rice with tempering.", "Rice", 1, 119),
            d("Dry Fruit Halwa", "Warm semolina halwa with dry fruits.", "Desserts", 1, 119),
            d("Kulfi", "Dense malai kulfi on a stick.", "Desserts", 1, 79),
            d("Masala Buttermilk", "Spiced buttermilk with curry leaves.", "Beverages", 1, 59),
            d("Sugarcane Juice", "Fresh sugarcane juice with lime.", "Beverages", 1, 69),
            d("Cutting Chai", "Strong cutting chai.", "Beverages", 1, 35),
        ],
        opening="10:00", closing="23:00", rating_count=1240,
    ),

    # 16 ------------------------------------------------------------------
    r(
        "Rolls & Wraps Co.", "Rolls, Wraps, North Indian", "MG Road",
        4.1, 24, 300, "both", "rolls",
        "Flat ₹50 OFF above ₹249",
        "Rolled tight and packed with flavour. Kathi rolls, shawarmas and rice bowls for people on the move.",
        [
            d("Chicken Tikka Roll", "Smoky chicken tikka, onions and chutney rolled in a flaky paratha.", "Recommended", 0, 179),
            d("Paneer Tikka Roll", "Charred paneer with peppers, mint chutney and onions.", "Recommended", 1, 159),
            d("Egg Double Roll", "Double egg omelette layered in a paratha roll.", "Recommended", 0, 149),
            d("Mutton Seekh Roll", "Juicy mutton seekh with onions and pudina chutney.", "Recommended", 0, 219),
            d("Chicken Wings", "Six peri peri chicken wings.", "Starters", 0, 219),
            d("Peri Peri Fries", "Crispy fries with peri peri seasoning.", "Starters", 1, 129),
            d("Veg Spring Roll", "Crisp vegetable spring rolls with sweet chilli dip.", "Starters", 1, 119),
            d("Chicken Shawarma Wrap", "Garlic mayo, pickles and shaved chicken in a soft wrap.", "Main Course", 0, 199),
            d("Aloo Tikki Wrap", "Spiced potato tikki, chutneys and crunchy onions.", "Main Course", 1, 129),
            d("Falafel Hummus Wrap", "Falafel, hummus, salad and tahini in a warm wrap.", "Main Course", 1, 169),
            d("Garlic Bread", "Toasted garlic bread with herbs.", "Breads", 1, 99),
            d("Chicken Rice Bowl", "Chicken tikka over herbed rice with salad.", "Rice", 0, 229),
            d("Paneer Rice Bowl", "Paneer tikka over herbed rice with salad.", "Rice", 1, 199),
            d("Chocolate Brownie", "Warm fudge brownie.", "Desserts", 1, 119),
            d("Cold Coffee", "Creamy cold coffee.", "Beverages", 1, 109),
            d("Lemon Iced Tea", "Chilled lemon iced tea.", "Beverages", 1, 89),
            d("Mango Smoothie", "Alphonso mango smoothie.", "Beverages", 1, 129),
        ],
        opening="11:00", closing="23:30", rating_count=870,
    ),
    # 17 ------------------------------------------------------------------
    r(
        "Wok & Roll", "Chinese, Indo-Chinese, Noodles", "Indiranagar",
        4.3, 33, 450, "both", "chinese",
        "Flat ₹100 OFF above ₹499",
        "Wok-tossed Indo-Chinese with serious heat. Hakka noodles, chilli chicken and momos steamed to order.",
        [
            d("Chicken Hakka Noodles", "Wok-tossed noodles with chicken, peppers and spring onion.", "Recommended", 0, 229, 149),
            d("Chilli Chicken", "Crisp chicken in a glossy chilli-garlic sauce with peppers.", "Recommended", 0, 269, 169),
            d("Burnt Garlic Fried Rice", "Fried rice with a deep burnt garlic flavour.", "Recommended", 1, 219, 139),
            d("Chicken Momos (8 pcs)", "Steamed momos with a spicy house chutney.", "Recommended", 0, 169),
            d("Veg Spring Rolls", "Crisp spring rolls with sweet chilli sauce.", "Starters", 1, 149),
            d("Chicken Lollipop", "Frenched chicken wings in a sticky chilli glaze.", "Starters", 0, 249),
            d("Crispy Corn", "Crunchy corn kernels tossed with pepper and herbs.", "Starters", 1, 169),
            d("Paneer Chilli", "Paneer cubes in a spicy chilli sauce.", "Starters", 1, 219),
            d("Kung Pao Chicken", "Chicken with peanuts, dried chillies and Sichuan pepper.", "Main Course", 0, 289),
            d("Schezwan Noodles", "Fiery schezwan noodles with vegetables.", "Main Course", 1, 239, 149),
            d("Thai Green Curry", "Creamy coconut green curry with vegetables and jasmine rice.", "Main Course", 1, 299),
            d("Chicken Manchurian", "Chicken dumplings in a tangy Manchurian gravy.", "Main Course", 0, 259),
            d("Egg Fried Rice", "Classic egg fried rice with spring onion.", "Rice", 0, 199, 129),
            d("Schezwan Fried Rice", "Hot and spicy schezwan fried rice.", "Rice", 1, 209, 139),
            d("Fried Ice Cream", "Crisp-coated vanilla ice cream.", "Desserts", 1, 159),
            d("Date Pancake", "Pan-fried date pancakes with sesame.", "Desserts", 1, 149),
            d("Jasmine Green Tea", "Fragrant jasmine tea.", "Beverages", 1, 79),
            d("Lemon Soda", "Sweet-salt lemon soda.", "Beverages", 1, 69),
            d("Thai Iced Tea", "Sweet, creamy Thai tea.", "Beverages", 1, 119),
        ],
        opening="11:30", closing="23:30", rating_count=1620,
    ),

    # 18 ------------------------------------------------------------------
    r(
        "Dragon Bowl", "Chinese, Asian, Momos", "HSR Layout",
        4.0, 35, 400, "both", "dragon",
        "20% OFF up to ₹80",
        "Pan-Asian bowls, momos and curries. Less oil, more wok hei.",
        [
            d("Steamed Chicken Momos", "Eight juicy chicken momos with fiery red chutney.", "Recommended", 0, 159),
            d("Chilli Garlic Noodles", "Noodles tossed with chilli, garlic and crunchy vegetables.", "Recommended", 1, 199, 129),
            d("Burmese Khow Suey", "Coconut noodle bowl with chicken, crispy toppings and lime.", "Recommended", 0, 289),
            d("Veg Manchurian", "Crisp vegetable balls in a soy-garlic gravy.", "Recommended", 1, 189),
            d("Crispy Chilli Baby Corn", "Baby corn in a sweet-spicy chilli glaze.", "Starters", 1, 179),
            d("Chicken Satay", "Grilled chicken skewers with peanut sauce.", "Starters", 0, 229),
            d("Prawn Tempura", "Light, crisp prawn tempura with ponzu mayo.", "Starters", 0, 349),
            d("Cheese Corn Balls", "Gooey cheese and corn balls, crumb-fried.", "Starters", 1, 169),
            d("Thai Red Curry", "Coconut red curry with vegetables and jasmine rice.", "Main Course", 1, 299),
            d("Chicken Katsu Curry", "Crumb-fried chicken with Japanese curry and rice.", "Main Course", 0, 319),
            d("Szechuan Chicken", "Chicken stir-fried with Szechuan pepper and dried chilli.", "Main Course", 0, 269),
            d("Mapo Tofu", "Silken tofu in a spicy bean sauce.", "Main Course", 1, 239),
            d("Jasmine Rice", "Steamed jasmine rice.", "Rice", 1, 119),
            d("Chicken Claypot Rice", "Soy-glazed chicken over rice in a claypot style.", "Rice", 0, 279),
            d("Mochi Ice Cream", "Soft mochi with vanilla ice cream.", "Desserts", 1, 149),
            d("Honey Noodles", "Crisp noodles drizzled with honey and sesame.", "Desserts", 1, 129),
            d("Thai Iced Coffee", "Sweet Thai coffee with condensed milk.", "Beverages", 1, 119),
            d("Blue Lagoon Mocktail", "Chilled blue curacao-style mocktail.", "Beverages", 1, 129),
            d("Green Tea", "Light jasmine green tea.", "Beverages", 1, 69),
        ],
        opening="12:00", closing="23:00", rating_count=690,
    ),

    # 19 ------------------------------------------------------------------
    r(
        "Napoli Pizza Co.", "Pizza, Italian, Pasta", "Church Street",
        4.5, 30, 700, "both", "pizza",
        "Flat ₹150 OFF above ₹699",
        "Neapolitan-style pizza with a blistered crust, plus pastas that taste like a Sunday in Italy. Vegetarian and non-veg both get plenty of love.",
        [
            d("Margherita Pizza", "San Marzano tomato, fior di latte and basil on a 24-hour dough.", "Recommended", 1, 299),
            d("Chicken Tikka Pizza", "Tandoori chicken, red onion and mint drizzle - the best of both worlds.", "Recommended", 0, 429),
            d("Paneer Makhani Pizza", "Paneer, makhani sauce and mozzarella. Desi and delicious.", "Recommended", 1, 399),
            d("Truffle Mushroom Pizza", "Mushrooms, truffle oil and parmesan.", "Recommended", 1, 449),
            d("Garlic Breadsticks", "Warm breadsticks with herbed butter.", "Starters", 1, 149),
            d("Cheesy Garlic Bread", "Garlic bread under a blanket of mozzarella.", "Starters", 1, 179),
            d("Peri Peri Fries", "Crispy fries with peri peri and aioli.", "Starters", 1, 139),
            d("Chicken Wings", "Sticky buffalo wings with a blue cheese dip.", "Starters", 0, 249),
            d("Penne Alfredo Pasta", "Creamy alfredo penne with parmesan.", "Main Course", 1, 299),
            d("Arrabbiata Pasta", "Spicy tomato penne with chilli and garlic.", "Main Course", 1, 279),
            d("Lasagna (Veg)", "Layered pasta with tomato, spinach and béchamel.", "Main Course", 1, 349),
            d("Spaghetti Aglio e Olio", "Spaghetti with garlic, olive oil and chilli flakes.", "Main Course", 1, 269),
            d("Tiramisu", "Coffee-soaked savoiardi with mascarpone cream.", "Desserts", 1, 199),
            d("Choco Lava Cake", "Molten chocolate cake with vanilla ice cream.", "Desserts", 1, 149),
            d("New York Cheesecake", "Dense baked cheesecake with berry compote.", "Desserts", 1, 219),
            d("Cold Coffee", "Italian-style cold coffee.", "Beverages", 1, 129),
            d("Virgin Mojito", "Mint, lime and soda.", "Beverages", 1, 119),
            d("Fresh Lime Soda", "Sweet or salted lime soda.", "Beverages", 1, 89),
        ],
        opening="12:00", closing="23:30", rating_count=2380,
    ),

    # 20 ------------------------------------------------------------------
    r(
        "Burger Barn", "Burgers, American, Fries", "Koramangala",
        4.2, 22, 400, "both", "burger",
        "Buy 1 Get 1 on Classic Burgers",
        "Smashed patties, squishy buns and unreasonable amounts of cheese. Grab a napkin.",
        [
            d("Classic Chicken Burger", "Crispy chicken, lettuce, tomato and house mayo.", "Recommended", 0, 199),
            d("Crispy Paneer Burger", "Golden paneer patty with slaw and spicy mayo.", "Recommended", 1, 179),
            d("Mutton Smash Burger", "Double smashed mutton patties, cheese and caramelised onion.", "Recommended", 0, 299),
            d("Loaded Cheese Fries", "Fries buried under cheese sauce, jalapenos and herbs.", "Recommended", 1, 169),
            d("Peri Peri Fries", "Crispy fries with peri peri dust.", "Starters", 1, 119),
            d("Onion Rings", "Beer-battered onion rings with dip.", "Starters", 1, 129),
            d("Chicken Popcorn", "Bite-sized crispy chicken with chilli mayo.", "Starters", 0, 149),
            d("Cheesy Nachos", "Corn chips with cheese sauce and salsa.", "Starters", 1, 169),
            d("Veg Aloo Tikki Burger", "Spiced potato tikki, chutney and crunchy onions.", "Main Course", 1, 129),
            d("Grilled Chicken Burger", "Grilled chicken breast, lettuce and garlic aioli.", "Main Course", 0, 219),
            d("BBQ Chicken Burger", "Chicken patty with smoky BBQ sauce and slaw.", "Main Course", 0, 239),
            d("Mushroom Swiss Burger", "Sautéed mushrooms and Swiss cheese on a veg patty.", "Main Course", 1, 249),
            d("Brownie Sundae", "Warm brownie with vanilla ice cream and chocolate sauce.", "Desserts", 1, 149),
            d("Chocolate Milkshake", "Thick chocolate shake with whipped cream.", "Beverages", 1, 149),
            d("Cold Coffee", "Creamy iced coffee.", "Beverages", 1, 119),
            d("Lemon Iced Tea", "Fresh lemon iced tea.", "Beverages", 1, 89),
        ],
        opening="11:00", closing="23:59", rating_count=1830,
    ),

    # 21 ------------------------------------------------------------------
    r(
        "Brew & Bite Cafe", "Cafe, Coffee, Continental", "Church Street",
        4.6, 20, 500, "both", "cafe",
        "Free cookie with coffee above ₹249",
        "A leafy cafe for slow mornings: proper coffee, loaded toasts, big sandwiches and a cheesecake that disappears by 4 pm.",
        [
            d("Cappuccino", "Double espresso, silky microfoam, a little cocoa.", "Recommended", 1, 149),
            d("Avocado Toast", "Sourdough, smashed avocado, chilli flakes and a soft egg.", "Recommended", 0, 249),
            d("Chicken Club Sandwich", "Triple-decker sandwich with chicken, egg and crisp lettuce.", "Recommended", 0, 269),
            d("Belgian Waffle", "Crisp waffle with maple syrup and berries.", "Recommended", 1, 229),
            d("Peri Peri Fries", "Cafe fries with peri peri and garlic aioli.", "Starters", 1, 139),
            d("Cheesy Nachos", "Nachos with cheese sauce, salsa and jalapenos.", "Starters", 1, 189),
            d("Chicken Wings", "Sticky honey-chilli wings.", "Starters", 0, 249),
            d("Penne Alfredo", "Creamy pasta with parmesan and herbs.", "Main Course", 1, 289),
            d("Veg Panini", "Grilled panini with mozzarella, pesto and veggies.", "Main Course", 1, 219),
            d("Chicken Caesar Salad", "Romaine, grilled chicken, croutons and Caesar dressing.", "Main Course", 0, 279),
            d("Butter Croissant", "Flaky, buttery croissant.", "Breads", 1, 119),
            d("Banana Bread", "Toasted banana bread with salted butter.", "Breads", 1, 149),
            d("Blueberry Cheesecake", "Creamy cheesecake with a blueberry swirl.", "Desserts", 1, 199),
            d("Chocolate Brownie", "Fudgy brownie with a scoop of vanilla.", "Desserts", 1, 149),
            d("Cold Brew", "Slow-steeped cold brew over ice.", "Beverages", 1, 169),
            d("Matcha Latte", "Ceremonial matcha with steamed milk.", "Beverages", 1, 189),
            d("Fresh Orange Juice", "Freshly squeezed orange juice.", "Beverages", 1, 149),
        ],
        opening="08:00", closing="22:00", rating_count=1460,
    ),

    # 22 ------------------------------------------------------------------
    r(
        "The Waffle Lab", "Desserts, Waffles, Shakes", "Indiranagar",
        4.4, 25, 450, "veg", "waffle",
        "20% OFF up to ₹100",
        "Small-batch waffles, excessive toppings and milkshakes that count as a meal. A dessert lab with a serious sugar problem.",
        [
            d("Belgian Chocolate Waffle", "Deep chocolate waffle with melted Belgian chocolate.", "Recommended", 1, 229),
            d("Strawberry Cream Waffle", "Waffle with whipped cream and fresh strawberries.", "Recommended", 1, 219),
            d("Nutella Banana Waffle", "Nutella, banana and toasted hazelnut.", "Recommended", 1, 249),
            d("Biscoff Waffle", "Caramelised biscuit spread with a Biscoff crumble.", "Recommended", 1, 239),
            d("Waffle Fries", "Crisp waffle-cut fries with cheese dip.", "Starters", 1, 129),
            d("Churros", "Cinnamon sugar churros with chocolate dip.", "Starters", 1, 149),
            d("Cheese Toastie", "Grilled cheese toastie with tomato chutney.", "Starters", 1, 169),
            d("Savoury Paneer Waffle", "Herbed waffle with paneer, peppers and mint mayo.", "Main Course", 1, 219),
            d("Masala Corn Waffle", "Spicy corn and coriander waffle with yoghurt drizzle.", "Main Course", 1, 199),
            d("Waffle Sundae", "Warm waffle, vanilla ice cream and chocolate sauce.", "Desserts", 1, 249),
            d("Brownie Waffle", "Waffle sandwich with a fudgy brownie centre.", "Desserts", 1, 259),
            d("Mini Pancake Stack", "Six mini pancakes with maple syrup.", "Desserts", 1, 199),
            d("Oreo Milkshake", "Oreo-loaded milkshake with whipped cream.", "Beverages", 1, 179),
            d("Cold Coffee", "Creamy cold coffee with ice cream.", "Beverages", 1, 139),
            d("Hot Chocolate", "Rich dark hot chocolate.", "Beverages", 1, 149),
        ],
        opening="10:00", closing="23:00", rating_count=1210,
    ),

    # 23 ------------------------------------------------------------------
    r(
        "Creamery Ice Cream Parlour", "Desserts, Ice Cream, Cakes", "Malleshwaram",
        4.5, 20, 300, "veg", "icecream",
        "Flat ₹50 OFF above ₹249",
        "Small-batch ice cream, thick sundaes and cakes by the slice. The after-dinner destination.",
        [
            d("Belgian Chocolate Sundae", "Chocolate ice cream, brownie, hot fudge and nuts.", "Recommended", 1, 199),
            d("Tender Coconut Ice Cream", "Tender coconut ice cream served in a coconut shell.", "Recommended", 1, 149),
            d("Mango Sorbet", "Dairy-free Alphonso mango sorbet.", "Recommended", 1, 129),
            d("Brownie Hot Fudge", "Warm brownie with vanilla ice cream and hot fudge.", "Recommended", 1, 219),
            d("Waffle Cone (2 scoops)", "Two scoops of your choice in a fresh waffle cone.", "Starters", 1, 129),
            d("Ice Cream Sandwich", "Vanilla ice cream between two chocolate cookies.", "Starters", 1, 149),
            d("Kesar Pista Kulfi", "Saffron pistachio kulfi.", "Desserts", 1, 129),
            d("Black Currant Scoop", "Black currant ice cream, one generous scoop.", "Desserts", 1, 99),
            d("Butterscotch Scoop", "Crunchy butterscotch ice cream.", "Desserts", 1, 99),
            d("Raspberry Cheesecake", "Baked cheesecake with raspberry compote.", "Desserts", 1, 199),
            d("Chocolate Truffle Pastry", "Rich chocolate truffle slice.", "Desserts", 1, 179),
            d("Red Velvet Pastry", "Red velvet with cream cheese frosting.", "Desserts", 1, 179),
            d("Oreo Shake", "Oreo milkshake with ice cream.", "Beverages", 1, 169),
            d("Mango Milkshake", "Thick mango milkshake.", "Beverages", 1, 159),
            d("Cold Coffee", "Iced coffee with vanilla ice cream.", "Beverages", 1, 129),
        ],
        opening="11:00", closing="23:30", rating_count=1640,
    ),

    # 24 ------------------------------------------------------------------
    r(
        "Green Bowl Salad Bar", "Healthy, Salads, Juices", "HSR Layout",
        4.3, 22, 400, "both", "healthy",
        "Free cold-pressed juice above ₹399",
        "Big bowls, bright vegetables and dressings made from scratch. Healthy food that doesn't feel like punishment.",
        [
            d("Mediterranean Quinoa Bowl", "Quinoa, chickpeas, cucumber, olives, feta and lemon dressing.", "Recommended", 1, 279),
            d("Grilled Paneer Salad", "Charred paneer, greens, cherry tomato and mint tahini.", "Recommended", 1, 249),
            d("Chicken Caesar Salad", "Grilled chicken, romaine, parmesan and a light Caesar dressing.", "Recommended", 0, 299),
            d("Avocado Smoothie Bowl", "Avocado, banana and spinach bowl with granola and seeds.", "Recommended", 1, 269),
            d("Hummus with Pita", "House hummus, olive oil and warm whole-wheat pita.", "Starters", 1, 199),
            d("Sweet Potato Fries", "Baked sweet potato fries with chipotle mayo.", "Starters", 1, 149),
            d("Beetroot Carpaccio", "Thin-sliced beetroot, goat cheese and candied walnuts.", "Starters", 1, 189),
            d("Thai Peanut Bowl", "Rice noodles, crunchy veg and a peanut-lime dressing.", "Main Course", 1, 289),
            d("Falafel Bowl", "Falafel, hummus, tabbouleh and pickled onions.", "Main Course", 1, 259),
            d("Teriyaki Chicken Bowl", "Grilled chicken, brown rice and teriyaki vegetables.", "Main Course", 0, 319),
            d("Multigrain Toast", "Toasted multigrain bread with avocado.", "Breads", 1, 79),
            d("Brown Rice Bowl", "Steamed brown rice with seasonal greens.", "Rice", 1, 169),
            d("Chia Pudding", "Coconut chia pudding with mango.", "Desserts", 1, 149),
            d("Banana Oat Cookie", "Chewy banana and oat cookie.", "Desserts", 1, 79),
            d("Cold Pressed Green Juice", "Spinach, apple, cucumber, lemon and ginger.", "Beverages", 1, 179),
            d("Berry Smoothie", "Mixed berries, yoghurt and honey.", "Beverages", 1, 199),
            d("Coconut Water", "Fresh tender coconut water.", "Beverages", 1, 89),
        ],
        opening="08:00", closing="22:00", rating_count=930,
    ),

    # 25 ------------------------------------------------------------------
    r(
        "Juice Junction", "Beverages, Juices, Healthy", "Whitefield",
        3.9, 18, 200, "veg", "juice",
        "Flat ₹30 OFF above ₹199",
        "Cold-pressed juices, smoothies and quick fruit bowls. Your five-a-day, sorted.",
        [
            d("Fresh Orange Juice", "Cold-pressed oranges, nothing added.", "Recommended", 1, 129),
            d("Mango Smoothie", "Alphonso mango, yoghurt and honey.", "Recommended", 1, 149),
            d("Watermelon Juice", "Chilled watermelon juice with mint.", "Recommended", 1, 99),
            d("Avocado Shake", "Creamy avocado shake with jaggery.", "Recommended", 1, 179),
            d("Fruit Bowl", "Seasonal fruit bowl with lime and chaat masala.", "Starters", 1, 149),
            d("Sprouts Chaat", "Sprouts, onion, tomato and tamarind chutney.", "Starters", 1, 99),
            d("Protein Power Bowl", "Quinoa, chickpeas, paneer and tahini dressing.", "Main Course", 1, 219),
            d("Dry Fruit Lassi", "Thick lassi with almonds and pistachios.", "Desserts", 1, 139),
            d("Chia Pudding", "Overnight chia pudding with berries.", "Desserts", 1, 129),
            d("Sugarcane Juice", "Fresh sugarcane juice with lime and ginger.", "Beverages", 1, 79),
            d("Tender Coconut Water", "Fresh tender coconut water.", "Beverages", 1, 69),
            d("Beetroot Carrot Juice", "Earthy beetroot and sweet carrot.", "Beverages", 1, 119),
            d("Cold Coffee", "Iced coffee with milk.", "Beverages", 1, 119),
        ],
        opening="08:00", closing="21:30", rating_count=480,
    ),
]

# ---------------------------------------------------------------------------
# Coupons, users and extra review voices
# ---------------------------------------------------------------------------

COUPONS = [
    {
        "code": "WELCOME50",
        "description": "50% off your first Munchzy order (up to ₹100)",
        "discount_type": "percent",
        "value": 50,
        "min_order": 199,
        "max_discount": 100,
        "first_order_only": 1,
    },
    {
        "code": "FREEDEL",
        "description": "Free delivery on orders above ₹149",
        "discount_type": "delivery",
        "value": 39,
        "min_order": 149,
        "max_discount": 39,
        "first_order_only": 0,
    },
    {
        "code": "MUNCHZY20",
        "description": "20% off up to ₹150 on orders above ₹299",
        "discount_type": "percent",
        "value": 20,
        "min_order": 299,
        "max_discount": 150,
        "first_order_only": 0,
    },
]

EXTRA_CUSTOMERS = [
    ("Ananya Iyer", "ananya@munchzy.demo", "9845012301", "Koramangala", "560034"),
    ("Rohan Das", "rohan@munchzy.demo", "9845012302", "Indiranagar", "560038"),
    ("Simran Kaur", "simran@munchzy.demo", "9845012303", "HSR Layout", "560102"),
    ("Vikram Rao", "vikram@munchzy.demo", "9845012304", "Whitefield", "560066"),
]

REVIEW_CATALOG = {
    "Hyderabadi Biryani House": [
        ("Ananya Iyer", 5, "Best biryani in Koramangala, period. The mutton just falls apart and the salan is dangerously good.", 2),
        ("Rohan Das", 4, "Quick delivery and lovely kebabs. Chicken 65 was slightly oily, but flavour was spot on.", 5),
        ("Simran Kaur", 5, "The paneer biryani surprised me - so fragrant and not oily at all. Will order again.", 9),
        ("Vikram Rao", 4, "Solid food, slightly long wait on a Sunday night. The double ka meetha made up for it.", 14),
    ],
    "Udupi Tiffin Corner": [
        ("Ananya Iyer", 5, "Dosas arrived crisp, which is a small miracle. The filter coffee is the real deal.", 3),
        ("Rohan Das", 4, "Comforting bisi bele bath. Wish the sambar had a bit more tang.", 8),
    ],
    "Napoli Pizza Co.": [
        ("Ananya Iyer", 5, "That blistered crust! Proper Neapolitan pizza in Bangalore. Tiramisu is a must.", 4),
        ("Vikram Rao", 4, "Great pizza, slightly pricey. The truffle mushroom is worth the splurge.", 11),
    ],
    "Brew & Bite Cafe": [
        ("Simran Kaur", 5, "My new work-from-cafe spot. Cappuccino and avocado toast are perfect.", 3),
        ("Rohan Das", 4, "Lovely vibe and good sandwiches. The cheesecake sells out fast for a reason.", 10),
    ],
    "Wok & Roll": [
        ("Vikram Rao", 4, "Proper wok hei on the noodles. Chilli chicken has a real kick.", 6),
    ],
}

ORDER_NOTES = {
    "placed": "Order placed. Waiting for the restaurant to accept.",
    "accepted": "Restaurant accepted your order.",
    "preparing": "The kitchen is preparing your food.",
    "out_for_delivery": "Your delivery partner is on the way.",
    "delivered": "Delivered. Enjoy your meal!",
    "cancelled": "Order cancelled.",
}


def _address_text(address) -> str:
    return f"{address['house']}, {address['street']}, {address['area']}, {address['city']} - {address['pincode']}"


def seed_database(db) -> None:
    user_ids = _seed_users(db)
    restaurant_ids = _seed_restaurants(db)
    _seed_coupons(db)
    _seed_extra_reviews(db, user_ids, restaurant_ids)
    _seed_orders(db, user_ids, restaurant_ids)
    _seed_favorites(db, user_ids, restaurant_ids)
    db.commit()


def _seed_users(db) -> dict:
    password_hash = generate_password_hash(DEMO_PASSWORD)
    demo_customers = [
        ("Aarav Mehta", "customer@munchzy.com", "9876543210"),
        *[(name, email, mobile) for name, email, mobile, _, _ in EXTRA_CUSTOMERS],
    ]
    ids = {}
    demo_addresses = {
        "customer@munchzy.com": [
            ("Home", "Flat 402, Palm Meadows", "80 Feet Road, 4th Block", "Koramangala", "560034", 1),
            ("Work", "WeWork Galaxy", "43 Residency Road", "MG Road", "560025", 0),
        ],
        "ananya@munchzy.demo": [("Home", "No. 21, Sunrise Apartments", "5th Cross, 2nd Block", "Koramangala", "560034", 1)],
        "rohan@munchzy.demo": [("Home", "No. 8, Lake View", "12th Main, HAL 2nd Stage", "Indiranagar", "560038", 1)],
        "simran@munchzy.demo": [("Home", "Flat 7B, Green Meadows", "27th Main, Sector 2", "HSR Layout", "560102", 1)],
        "vikram@munchzy.demo": [("Home", "Villa 14, Palm Grove", "Whitefield Main Road", "Whitefield", "560066", 1)],
    }
    for name, email, mobile in demo_customers:
        cur = db.execute(
            "INSERT INTO users (role, name, email, mobile, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("customer", name, email, mobile, password_hash, now_str(-60 * 24 * 30)),
        )
        ids[email] = cur.lastrowid
        for label, house, street, area, pincode, is_default in demo_addresses.get(email, []):
            db.execute(
                """INSERT INTO addresses (user_id, label, house, street, area, city, pincode, is_default, created_at)
                   VALUES (?, ?, ?, ?, ?, 'Bengaluru', ?, ?, ?)""",
                (cur.lastrowid, label, house, street, area, pincode, is_default, now_str(-60 * 24 * 29)),
            )

    cur = db.execute(
        "INSERT INTO users (role, name, email, mobile, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("owner", "Kabir Khan", "owner@munchzy.com", "9812345670", password_hash, now_str(-60 * 24 * 45)),
    )
    ids["owner@munchzy.com"] = cur.lastrowid
    return ids


def _seed_restaurants(db) -> dict:
    from utils import FOOD_CATEGORIES

    ids = {}
    for data in RESTAURANTS:
        owner_id = None
        if data["name"] == "Hyderabadi Biryani House":
            owner_id = db.execute(
                "SELECT id FROM users WHERE email = 'owner@munchzy.com'"
            ).fetchone()["id"]
        cur = db.execute(
            """
            INSERT INTO restaurants
                (owner_id, name, cuisines, description, address, area, city, rating,
                 rating_count, delivery_time, price_for_two, opening_time, closing_time,
                 veg_type, image, offer, is_open)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                owner_id, data["name"], data["cuisines"], data["description"],
                data["address"], data["area"], data["city"], data["rating"],
                data["rating_count"], data["delivery_time"], data["price_for_two"],
                data["opening_time"], data["closing_time"], data["veg_type"],
                data["image"], data["offer"], data["is_open"],
            ),
        )
        restaurant_id = cur.lastrowid
        ids[data["name"]] = restaurant_id

        found_categories = []
        for dish in data["dishes"]:
            if dish["category"] not in found_categories:
                found_categories.append(dish["category"])
        ordered = [c for c in FOOD_CATEGORIES if c in found_categories]
        ordered += [c for c in found_categories if c not in ordered]
        for index, category in enumerate(ordered):
            db.execute(
                "INSERT INTO menu_categories (restaurant_id, name, sort_order) VALUES (?, ?, ?)",
                (restaurant_id, category, index),
            )

        for dish in data["dishes"]:
            db.execute(
                """
                INSERT INTO dishes
                    (restaurant_id, name, description, category, is_veg, image,
                     price_full, price_half, selling_type, is_available, is_recommended)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    restaurant_id, dish["name"], dish["description"], dish["category"],
                    dish["is_veg"], dish["image"], dish["price_full"], dish["price_half"],
                    dish["selling_type"], dish["is_recommended"],
                ),
            )
    return ids


def _seed_coupons(db) -> None:
    for coupon in COUPONS:
        db.execute(
            """INSERT INTO coupons (code, description, discount_type, value, min_order,
                                    max_discount, first_order_only, is_active)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
            (
                coupon["code"], coupon["description"], coupon["discount_type"],
                coupon["value"], coupon["min_order"], coupon["max_discount"],
                coupon["first_order_only"],
            ),
        )


def _seed_extra_reviews(db, user_ids, restaurant_ids) -> None:
    email_by_name = {
        "Aarav Mehta": "customer@munchzy.com",
        "Ananya Iyer": "ananya@munchzy.demo",
        "Rohan Das": "rohan@munchzy.demo",
        "Simran Kaur": "simran@munchzy.demo",
        "Vikram Rao": "vikram@munchzy.demo",
    }
    for restaurant_name, reviews in REVIEW_CATALOG.items():
        restaurant_id = restaurant_ids.get(restaurant_name)
        if not restaurant_id:
            continue
        for reviewer, rating, comment, days_ago in reviews:
            user_id = user_ids.get(email_by_name.get(reviewer, ""))
            if not user_id:
                continue
            db.execute(
                """INSERT INTO reviews (restaurant_id, user_id, order_id, rating, comment, created_at)
                   VALUES (?, ?, NULL, ?, ?, ?)""",
                (restaurant_id, user_id, rating, comment, now_str(-days_ago * 24 * 60)),
            )


def _seed_orders(db, user_ids, restaurant_ids) -> None:
    def address_for(user_id):
        address = db.execute(
            "SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, id LIMIT 1",
            (user_id,),
        ).fetchone()
        return _address_text(address) if address else "Bengaluru"

    def seed_order(email, restaurant_name, specs, status, payment_method, minutes_ago,
                   review=None):
        user_id = user_ids[email]
        restaurant = db.execute(
            "SELECT * FROM restaurants WHERE id = ?", (restaurant_ids[restaurant_name],)
        ).fetchone()
        items = []
        subtotal = 0
        for dish_name, portion, quantity in specs:
            dish = db.execute(
                "SELECT * FROM dishes WHERE restaurant_id = ? AND name = ?",
                (restaurant["id"], dish_name),
            ).fetchone()
            if not dish:
                raise RuntimeError(f"Seed dish not found: {dish_name} at {restaurant_name}")
            if portion == "Half" and not dish["price_half"]:
                portion = "Full"
            unit_price = dish["price_half"] if portion == "Half" else dish["price_full"]
            items.append((dish, portion, int(unit_price), quantity))
            subtotal += int(unit_price) * quantity

        delivery_fee = delivery_fee_for(subtotal)
        bill = make_bill(subtotal, delivery_fee, 0)
        payment_status = "cod" if payment_method == "Cash on Delivery" else "paid"
        partner = DELIVERY_PARTNERS[user_id % len(DELIVERY_PARTNERS)]
        created_minutes = -minutes_ago

        if status == "cancelled":
            steps = ["placed", "cancelled"]
        else:
            steps = ["placed", "accepted", "preparing", "out_for_delivery", "delivered"]
            steps = steps[: steps.index(status) + 1]

        offsets = [0, 3, 9, 20, 34]
        times = []
        for index in range(len(steps)):
            delta = min(offsets[index], max(minutes_ago - 1, 0))
            times.append(now_str(created_minutes + delta))
        delivered_at = times[-1] if status == "delivered" else None
        updated_at = times[-1]

        cur = db.execute(
            """
            INSERT INTO orders
                (user_id, restaurant_id, address_text, status, payment_method, payment_status,
                 item_total, delivery_fee, gst, platform_fee, discount, grand_total, coupon_code,
                 delivery_partner, delivery_partner_phone, auto_track, created_at, updated_at, delivered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, NULL, ?, ?, 0, ?, ?, ?)
            """,
            (
                user_id, restaurant["id"], address_for(user_id), status, payment_method,
                payment_status, bill["item_total"], bill["delivery_fee"], bill["gst"],
                bill["platform_fee"], bill["grand_total"], partner[0], partner[1],
                times[0], updated_at, delivered_at,
            ),
        )
        order_id = cur.lastrowid
        for dish, portion, unit_price, quantity in items:
            db.execute(
                """INSERT INTO order_items (order_id, dish_id, name, portion, unit_price, quantity, instructions)
                   VALUES (?, ?, ?, ?, ?, ?, '')""",
                (order_id, dish["id"], dish["name"], portion, unit_price, quantity),
            )
        for index, step in enumerate(steps):
            note = ORDER_NOTES[step]
            if status == "cancelled" and step == "cancelled":
                note = "Cancelled by customer before preparation started."
            db.execute(
                "INSERT INTO order_events (order_id, status, note, created_at) VALUES (?, ?, ?, ?)",
                (order_id, step, note, times[index]),
            )

        if review and status == "delivered":
            rating, comment = review
            db.execute(
                """INSERT INTO reviews (restaurant_id, user_id, order_id, rating, comment, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (restaurant["id"], user_id, order_id, rating, comment, delivered_at),
            )
        return order_id

    # Demo customer's order history at the demo owner's restaurant -----------
    seed_order(
        "customer@munchzy.com", "Hyderabadi Biryani House",
        [("Hyderabadi Chicken Dum Biryani", "Full", 1), ("Sweet Lassi", "Full", 2)],
        "delivered", "UPI", 60 * 24 * 6,
        review=(5, "The dum biryani was unreal - saffron, tender chicken, and that mirchi ka salan! Reached hot."),
    )
    seed_order(
        "customer@munchzy.com", "Hyderabadi Biryani House",
        [("Mutton Dum Biryani", "Full", 1), ("Butter Naan", "Full", 2)],
        "delivered", "Cash on Delivery", 60 * 24 * 3,
        review=(4, "Generous portion and lovely mutton. Naan could have been softer, but I'd order again."),
    )
    seed_order(
        "customer@munchzy.com", "Hyderabadi Biryani House",
        [("Paneer Tikka Biryani", "Half", 1), ("Double Ka Meetha", "Full", 1)],
        "delivered", "UPI", 60 * 26,
        review=(5, "Paneer biryani was fragrant and light. Double ka meetha was the perfect finish."),
    )
    seed_order(
        "customer@munchzy.com", "Hyderabadi Biryani House",
        [("Chicken 65", "Full", 1), ("Butter Naan", "Full", 1)],
        "out_for_delivery", "UPI", 28,
    )
    seed_order(
        "customer@munchzy.com", "Hyderabadi Biryani House",
        [("Hyderabadi Chicken Dum Biryani", "Full", 1), ("Sweet Lassi", "Full", 1)],
        "preparing", "UPI", 12,
    )
    seed_order(
        "customer@munchzy.com", "Hyderabadi Biryani House",
        [("Chicken 65", "Full", 1)],
        "placed", "Cash on Delivery", 2,
    )

    # Other customers keep the owner dashboard lively ----------------------
    seed_order(
        "ananya@munchzy.demo", "Hyderabadi Biryani House",
        [("Paneer Tikka Biryani", "Full", 1), ("Qubani Ka Meetha", "Full", 1)],
        "delivered", "UPI", 60 * 3,
    )
    seed_order(
        "rohan@munchzy.demo", "Hyderabadi Biryani House",
        [("Mutton Dum Biryani", "Full", 1), ("Sweet Lassi", "Full", 1)],
        "delivered", "UPI", 60 * 24 * 4,
    )
    seed_order(
        "simran@munchzy.demo", "Hyderabadi Biryani House",
        [("Veg Shammi Kebab", "Full", 1), ("Dal Tadka", "Half", 1), ("Tandoori Roti", "Full", 2)],
        "delivered", "Cash on Delivery", 60 * 24 * 2,
    )

    # A few orders at other restaurants for the demo customer --------------
    seed_order(
        "customer@munchzy.com", "Napoli Pizza Co.",
        [("Margherita Pizza", "Full", 1), ("Tiramisu", "Full", 1)],
        "delivered", "UPI", 60 * 24 * 5,
        review=(4, "Lovely blistered crust and a proper tiramisu. Wish it stayed hotter on the ride over."),
    )
    seed_order(
        "customer@munchzy.com", "Wok & Roll",
        [("Chicken Hakka Noodles", "Full", 1), ("Chicken Momos (8 pcs)", "Full", 1)],
        "delivered", "Cash on Delivery", 60 * 24 * 2,
    )
    seed_order(
        "customer@munchzy.com", "Burger Barn",
        [("Classic Chicken Burger", "Full", 1)],
        "cancelled", "UPI", 60 * 24 * 4,
    )


def _seed_favorites(db, user_ids, restaurant_ids) -> None:
    demo_id = user_ids["customer@munchzy.com"]
    for restaurant_name in ("Hyderabadi Biryani House", "Napoli Pizza Co.", "Brew & Bite Cafe"):
        db.execute(
            "INSERT INTO favorites (user_id, restaurant_id) VALUES (?, ?)",
            (demo_id, restaurant_ids[restaurant_name]),
        )

