"""StoryVerse AI — Original Seed Data (Users, Genres, Multi-Chapter Stories, Reviews)."""
from __future__ import annotations

from backend.database.connection import fetch_one, execute_write
from backend.database.init_db import init_database
from backend.models.user_model import create_user
from backend.models.story_model import add_chapter, create_story
from backend.models.interaction_model import upsert_review, upsert_reading_history


SEED_GENRES = [
    ("Fantasy", "fantasy", "Arcane realms, starlit citadels, and mythic journeys."),
    ("Romance", "romance", "Tender connections, poetic letters, and second chances."),
    ("Horror", "horror", "Chilling shadows, haunted echoes, and uncanny dread."),
    ("Adventure", "adventure", "Expeditions across untamed peaks and emerald seas."),
    ("Mystery", "mystery", "Cryptic clues, clockwork puzzles, and midnight detectives."),
    ("Sci-Fi", "sci-fi", "Orbital stations, neural archives, and distant horizons."),
]


def seed_database() -> None:
    init_database()
    existing_genre = fetch_one("SELECT id FROM genres LIMIT 1")
    if existing_genre:
        return

    genre_ids: dict[str, int] = {}
    for name, theme_key, desc in SEED_GENRES:
        gid = execute_write(
            "INSERT INTO genres (name, theme_key, description) VALUES (%s, %s, %s)",
            (name, theme_key, desc),
        )
        genre_ids[name] = gid

    maya_id = create_user(
        "maya_k",
        "maya@storyverse.local",
        "StoryVerse123!",
        role="author",
        bio="Speculative fiction writer exploring luminous worlds and ancient libraries.",
        preferred_language="English",
        favorite_genres=["Fantasy", "Mystery"],
    )
    arjun_id = create_user(
        "arjun_v",
        "arjun@storyverse.local",
        "StoryVerse123!",
        role="author",
        bio="Bilingual storyteller crafting Tamil and English coastal mysteries.",
        preferred_language="Tamil",
        favorite_genres=["Mystery", "Adventure"],
    )
    elena_id = create_user(
        "elena_r",
        "elena@storyverse.local",
        "StoryVerse123!",
        role="author",
        bio="Poetic romance and atmospheric horror novelist.",
        preferred_language="English",
        favorite_genres=["Romance", "Horror"],
    )
    admin_id = create_user(
        "story_admin",
        "admin@storyverse.local",
        "AdminVerse123!",
        role="admin",
        bio="StoryVerse Platform Moderator",
        preferred_language="English",
        favorite_genres=["Sci-Fi", "Fantasy"],
    )

    stories = [
        {
            "author_id": maya_id,
            "genre": "Fantasy",
            "title": "The Glass Astrolabe of Aethel",
            "language": "English",
            "cover": "/static/covers/fantasy.svg",
            "views": 1840,
            "description": "When apprentice cartographer Lyra discovers a fractured sky-compass beneath the Cloud Spire, she must chart the vanished constellations before winter freezes the floating archipelago.",
            "chapters": [
                (
                    "The Vault Beneath the Spire",
                    "High above the silver mist of Aethel, bells chimed the seventh hour as Lyra descended the spiral brass staircase.\n\n"
                    "Unlike the upper observatory, where senior starweavers debated orbital tides, the sub-vault smelled of cedar resin and ozone. Inside a velvet-lined coffer rested an astrolabe blown from iridescent sea-glass, its concentric rings etched with stars that no longer appeared on any imperial chart.\n\n"
                    "As Lyra lifted the instrument, its sapphire needle trembled and pointed straight toward the Forbidden Rift. Beside her, her mentor Master Orin whispered that the lost seventh island was awakening after three centuries of silence.",
                ),
                (
                    "Maps Written in Light",
                    "By midnight, Lyra spread parchment across the oak table and aligned the glass astrolabe with a lantern flame.\n\n"
                    "Golden filaments of light spilled across the desk, sketching sea-lanes, wind currents, and a submerged harbor guarded by stone Leviathans. Orin warned that the Guild of Cinders would seal the spire if they learned the compass still worked.\n\n"
                    "Before dawn, Lyra packed her brass sextant, a satchel of storm-tea, and the glowing astrolabe, stepping onto the sky-dock where Captain Sera's air-skiff waited in the fog.",
                ),
            ],
        },
        {
            "author_id": elena_id,
            "genre": "Romance",
            "title": "Monsoon Letters from Pondicherry",
            "language": "English",
            "cover": "/static/covers/romance.svg",
            "views": 1520,
            "description": "Two bookbinders separated by an ocean rediscover each other through anonymous marginalia tucked inside rare volumes shipped across the Bay of Bengal.",
            "chapters": [
                (
                    "Notes in the Margin",
                    "Rain drummed softly on the yellow stucco roof of Ananya's bindery on Rue Romain Rolland as she unlaced a parcel of linen-bound poetry.\n\n"
                    "Pressed inside the final page was a dried bougainvillea petal and a neat fountain-pen note: 'For whoever repairs the spine, notice how the third stanza echoes the harbour bell at dusk.'\n\n"
                    "Smiling despite the damp afternoon, Ananya dipped her nib into plum ink and wrote a reply on the endpaper before posting the restored edition back to Dev in Lisbon.",
                ),
                (
                    "The Second Monsoon",
                    "Six months and four restored volumes later, Ananya recognized Dev's handwriting instantly—steady loops with an upward slant whenever he quoted coastal poets.\n\n"
                    "When a parcel arrived without a book inside, containing only a train ticket from Chennai and a folded paper boat, the workshop bells rang as Dev stepped out from beneath a rain-soaked umbrella.",
                ),
            ],
        },
        {
            "author_id": arjun_id,
            "genre": "Mystery",
            "title": "The Midnight Lantern of Mylapore",
            "language": "Tamil",
            "cover": "/static/covers/mystery.svg",
            "views": 1390,
            "description": "Every full moon, an antique brass lantern lights up inside a locked heritage library in Chennai, leading archivist Kavin to an unsolved cipher from 1924.",
            "chapters": [
                (
                    "The Locked Reading Room",
                    "At 11:45 PM, the temple tank of Mylapore lay mirror-still under silver clouds while Kavin checked the library register.\n\n"
                    "Through the frosted ventilator of the East Wing, a steady amber glow flickered where no wiring existed. When Kavin unlocked the teak doors with the caretaker's iron key, the room was empty—save for a brass railway lantern and a palm-leaf index card bearing three Tamil numerals.\n\n"
                    "Detective Meera arrived within twenty minutes, noting fresh sandalwood dust near the clockwork catalogue cabinet.",
                ),
                (
                    "Echoes in the Index",
                    "Meera and Kavin cross-referenced the numerals against the 1924 maritime ledger.\n\n"
                    "Each digit corresponded to a shelf, a folio, and a line of classical poetry that spelled out the location of a hidden tin dispatch box sealed behind the mezzanine tiles—revealing why the old watchman had left the lantern burning every month.",
                ),
            ],
        },
        {
            "author_id": elena_id,
            "genre": "Horror",
            "title": "Whispers of Saltglass Manor",
            "language": "English",
            "cover": "/static/covers/horror.svg",
            "views": 1245,
            "description": "Hired to inventory an isolated cliffside estate before demolition, acoustic restorer Nadia hears footsteps inside recordings of rooms that are completely empty.",
            "chapters": [
                (
                    "Dead Air on Track Four",
                    "Saltglass Manor perched above blackened sea stacks where the Atlantic fog never quite lifted before noon.\n\n"
                    "Nadia set up her condenser microphones in the shuttered ballroom to capture room-tone for the heritage archive. When she played back the waveform in her headphones that evening, a soft, rhythmic tapping answered her own breathing—three seconds after she had left the room.\n\n"
                    "Down the corridor, the wallpaper peeled back around a bricked-up doorway that was not drawn on any surveyor's blueprint.",
                ),
                (
                    "The Tide Below the Floorboards",
                    "When the midnight tide surged beneath the headland, the floorboards of the ballroom trembled like a drumhead.\n\n"
                    "Nadia's lantern caught faint wet footprints leading from the bricked doorway straight to her tripod—stopping exactly where her voice recorder still blinked red.",
                ),
            ],
        },
        {
            "author_id": arjun_id,
            "genre": "Adventure",
            "title": "Across the Cardamom Ridge",
            "language": "Malayalam",
            "cover": "/static/covers/adventure.svg",
            "views": 1110,
            "description": "A botanist and a young mountain tracker brave monsoon landslides in the Western Ghats to rescue an ancient seed sanctuary.",
            "chapters": [
                (
                    "Mist Over Munnar",
                    "Dawn broke violet over the tea terraces as Rohan tightened the canvas straps of his botanical press.\n\n"
                    "Guide Tara pointed toward the upper cloud forest where the suspension footbridge had washed away overnight. Carrying heirloom rice seeds and wild orchid cuttings in sealed bamboo tubes, they took the forgotten spice-trail hugging the limestone cliff.",
                ),
                (
                    "The Canopy Crossing",
                    "Rohan steadied his breath as Tara anchored rope lines across the roaring mountain stream.\n\n"
                    "By sunset they reached the stone seed-vault high on Anamudi's shoulder, lighting the signal flare so the valley rangers knew the sanctuary had survived the storm.",
                ),
            ],
        },
        {
            "author_id": maya_id,
            "genre": "Sci-Fi",
            "title": "Orbital Archive Nine",
            "language": "English",
            "cover": "/static/covers/scifi.svg",
            "views": 1680,
            "description": "A lone memory curator aboard a solar-sail station discovers an unindexed human lullaby pulsing inside the deep-space telemetry buffer.",
            "chapters": [
                (
                    "Signal in the Quiet Sector",
                    "Station Nine orbited four million kilometers sunward of Ceres, its golden solar sails humming softly as cosmic dust brushed the hull.\n\n"
                    "Archivist Elias monitored forty petabytes of Earth's cultural backups until an anomaly flagged sector 09-Delta: a four-bar melody sung in a warm contralto voice, timestamped twelve years after the last courier drone had departed.\n\n"
                    "With his shipboard AI, Iris, Elias traced the carrier wave back toward an unmapped ice comet.",
                ),
                (
                    "The Beacon of Ice",
                    "Adjusting the sail trim by two degrees, Elias steered the station's optical dish toward the comet's tail.\n\n"
                    "Through the interference emerged a coherent laser burst—proving that the lost colony vessel Dawnlight had survived and built a relay inside the ice.",
                ),
            ],
        },
    ]

    first_story_id = None
    first_chapter_id = None
    for idx, item in enumerate(stories):
        sid = create_story(
            author_id=item["author_id"],
            genre_id=genre_ids[item["genre"]],
            title=item["title"],
            description=item["description"],
            language=item["language"],
            cover_image=item["cover"],
            status="published",
        )
        execute_write("UPDATE stories SET views = %s WHERE id = %s", (item["views"], sid))
        for ch_title, ch_body in item["chapters"]:
            cid = add_chapter(sid, ch_title, ch_body)
            if first_story_id is None:
                first_story_id = sid
                first_chapter_id = cid
        upsert_review(admin_id if idx % 2 == 0 else maya_id, sid, 5 if idx % 2 == 0 else 4, "Immersive pacing and vivid atmosphere!")

    if first_story_id and first_chapter_id:
        upsert_reading_history(maya_id, first_story_id, first_chapter_id, 55)


if __name__ == "__main__":
    seed_database()
    print("StoryVerse sample data seeded successfully.")
