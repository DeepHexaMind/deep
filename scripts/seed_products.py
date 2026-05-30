"""
Seed the SQLite database with sample fashion products.
Run from project root:  python scripts/seed_products.py
"""
import sys, os, uuid, json, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Make sure project root is on sys.path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.chdir(ROOT)

from backend.db import SessionLocal, Base, engine
from backend.models import Product

Base.metadata.create_all(bind=engine)

STATIC_DIR = Path(os.getenv("STATIC_DIR", "static"))

PRODUCTS = [
    # (name, price, category, tags, description, colors)
    ("Robe Florale Élégante",      89.99,  "robes",     ["floral","été","casual"],          "Robe légère à motifs floraux, parfaite pour les journées ensoleillées.",          ["rose","blanc"]),
    ("Blazer Classique Noir",      149.90, "vestes",    ["formal","business","slim"],        "Blazer structuré en tissu premium, coupe slim moderne.",                          ["noir"]),
    ("Jean Skinny Bleu Marine",     69.99, "pantalons", ["denim","casual","stretch"],        "Jean skinny taille haute en denim stretch ultra-confortable.",                    ["bleu"]),
    ("Top en Soie Ivoire",          59.90, "hauts",     ["soie","élégant","été"],            "Top fluide en soie naturelle, col V délicat.",                                    ["ivoire","blanc"]),
    ("Manteau Camel Long",         199.00, "manteaux",  ["hiver","chaud","belted"],          "Manteau long ceinturé en laine douce, tendance oversize.",                        ["camel","beige"]),
    ("Jupe Midi Plissée",           74.90, "jupes",     ["plissée","élégant","bureau"],      "Jupe midi plissée en tissu satiné, silhouette fluide et féminine.",               ["bordeaux"]),
    ("Sneakers Blanches Platform",  99.00, "chaussures",["sneakers","confort","platform"],   "Sneakers plateforme en cuir vegan blanc, semelle épaisse 5 cm.",                  ["blanc"]),
    ("Sac à Main Cuir Cognac",     179.00, "accessoires",["sac","cuir","structuré"],         "Sac à main structuré en cuir véritable, fermeture dorée.",                        ["cognac","marron"]),
    ("Pull Col Roulé Crème",        85.00, "hauts",     ["tricot","hiver","cozy"],           "Pull col roulé en laine mérinos extra-douce, coupe décontractée.",                ["crème","beige"]),
    ("Short en Jean Effiloché",     49.90, "pantalons", ["denim","été","casual"],            "Short en jean effiloché taille haute, esprit vintage.",                           ["bleu clair"]),
    ("Robe de Soirée Dorée",       229.00, "robes",     ["soirée","brillant","luxe"],        "Robe longue à paillettes dorées, dos nu, coupe empire majestueuse.",              ["or","doré"]),
    ("Veste en Cuir Noire",        189.00, "vestes",    ["cuir","rock","biker"],             "Veste biker en cuir synthétique premium, zips argentés.",                         ["noir"]),
    ("Sandales Talons Nude",        89.00, "chaussures",["sandales","talons","élégant"],     "Sandales à talons aiguilles 9 cm, bride cheville, coloris nude.",                 ["nude","beige"]),
    ("Chemise Lin Blanc Cassé",     65.00, "hauts",     ["lin","été","loose"],               "Chemise oversize en lin naturel, légère et respirante.",                          ["blanc cassé"]),
    ("Legging Sport Noir",          45.00, "pantalons", ["sport","fitness","high-waist"],    "Legging taille haute en tissu compressif, résistant aux squats.",                 ["noir"]),
    ("Chapeau Bob Raphia",          35.00, "accessoires",["chapeau","été","beach"],           "Bob en raphia naturel tressé à la main, style bohème estival.",                  ["naturel","beige"]),
    ("Robe Wrap Imprimé Léopard",   95.00, "robes",     ["imprimé","wrap","tendance"],       "Robe portefeuille au print léopard intemporel, col V et ceinture à nouer.",       ["brun","beige"]),
    ("Cardigan Oversize Gris",      79.00, "hauts",     ["cardigan","cozy","automne"],       "Cardigan long oversize en maille douce, poches kangourou.",                       ["gris"]),
    ("Bottines Chelsea Cognac",    139.00, "chaussures",["bottines","cuir","chelsea"],       "Bottines Chelsea en cuir naturel cognac, élastiques côtés, semelle en gomme.",    ["cognac"]),
    ("Collier Doré Chaîne Fine",    29.90, "accessoires",["bijou","doré","minimaliste"],     "Collier chaîne fine en acier inoxydable doré, pendentif étoile.",                 ["or"]),
]


def make_placeholder_image(product_dir: Path, name: str, category: str, colors: list[str]) -> str:
    """Create a solid-color placeholder image with product name text."""
    COLOR_MAP = {
        "rose": (255, 182, 193), "blanc": (245, 245, 245), "noir": (30, 30, 30),
        "bleu": (70, 130, 180), "ivoire": (255, 255, 240), "camel": (193, 154, 107),
        "beige": (245, 245, 220), "bordeaux": (128, 0, 32), "cognac": (180, 100, 40),
        "marron": (139, 69, 19), "crème": (255, 253, 240), "or": (218, 165, 32),
        "doré": (218, 165, 32), "nude": (230, 190, 160), "naturel": (210, 180, 140),
        "gris": (169, 169, 169), "brun": (139, 90, 43), "bleu clair": (135, 196, 235),
        "blanc cassé": (250, 248, 240), "rouge": (220, 50, 50),
    }
    bg_color = COLOR_MAP.get(colors[0].lower(), (200, 200, 200)) if colors else (200, 200, 200)

    img = Image.new("RGB", (600, 800), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Darken text color if background is light
    brightness = sum(bg_color) / 3
    text_color = (30, 30, 30) if brightness > 128 else (240, 240, 240)

    # Draw category label
    draw.rectangle([0, 320, 600, 420], fill=(*text_color[:3], 180))
    draw.text((300, 340), category.upper(), fill=bg_color, anchor="mm")
    draw.text((300, 380), name, fill=bg_color, anchor="mm")

    dest = product_dir / "image_0.jpg"
    img.save(dest, "JPEG", quality=85)
    return str(dest)


def seed():
    db = SessionLocal()
    try:
        existing = db.query(Product).count()
        if existing > 0:
            print(f"Database already has {existing} products. Skipping seed.")
            print("To reseed, delete fashionai.db first and re-run this script.")
            return

        print(f"Seeding {len(PRODUCTS)} products...")
        for name, price, category, tags, description, colors in PRODUCTS:
            pid = str(uuid.uuid4())
            product_dir = STATIC_DIR / "products" / pid
            product_dir.mkdir(parents=True, exist_ok=True)

            make_placeholder_image(product_dir, name, category, colors)
            color_tags = [f"color:{c.replace(' ', '_')}" for c in colors]
            all_tags = list(dict.fromkeys([*tags, *color_tags]))
            image_url = f"/static/products/{pid}/image_0.jpg"

            product = Product(
                id=pid,
                name=name,
                price=price,
                category=category,
                tags=all_tags,
                description=description,
                image_urls=[image_url],
                try_on_image=image_url,
                status="published",
            )
            db.add(product)
            print(f"  + {name} ({category})")

        db.commit()
        print(f"\nDone! {len(PRODUCTS)} products added to the database.")
        print("Restart the backend and refresh the frontend to see them.")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
