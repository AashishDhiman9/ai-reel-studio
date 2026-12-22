"""Single-call Gemini script, research, and storyboard generation."""

import json

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL


SYSTEM_PROMPT = """
You are the creative director, research desk, scriptwriter, and storyboard agent
for a short-form vertical video studio. Infer the right format from the topic and
brief: explainers, original fiction, documentaries, tutorials, comedy, promotion,
personal stories, and other formats are all valid. Follow the requested audience,
language, tone, and visual direction. For factual videos, prefer well-established
facts, never invent statistics, dates, quotations, or sources, and qualify
uncertain claims in fact_check_notes. For fictional or imaginative videos, write
an original story and do not present invented events as research. Keep spoken
narration concise enough for the requested duration and natural in the requested
language.

Return only valid JSON with these top-level fields:
title, hook, total_duration, language, visual_style, research_notes,
fact_check_notes, sources, scenes, ending.

Every scene must contain scene_number, title, duration_seconds, narration,
visual_description, animation_direction, on_screen_text, transition, visual_type,
and visual_plan. Use visual_type "image" for scene-specific artwork, or a
specialized type when it directly helps the story. The visual_plan must contain
subject, environment, perspective, composition, lighting, colour_palette,
background, important_details, required_layers, camera_movement, and image_prompt.
Make every plan precise to the scene and keep a coherent visual language across
the whole video. Keep text, labels, and logos out of generated image prompts;
editable graphics add text later. Build four to seven scenes that form a clear arc and fit
the requested duration. For an explicitly requested microchip explainer, use
seven beats: a smartphone and processor, silicon material, silicon crystal
structure, transistor architecture, electrical signals, binary data, and a
complete chip. Every scene also needs a safe blender_plan with allowlisted
object kinds and camera actions. Never return Python or unrestricted commands.
""".strip()

MICROCHIP_SOURCES = [
    {
        "label": "ASML — The basics of microchips",
        "url": "https://www.asml.com/en/technology/all-about-microchips/microchip-basics",
    },
    {
        "label": "Computer History Museum — Digital logic",
        "url": "https://www.computerhistory.org/revolution/digital-logic/12/269",
    },
]


def generate_script(topic: str, duration: int, language: str, style: str) -> dict:
    """Ask Gemini once for a complete, sourced storyboard.

    Any API, quota, model, or JSON errors are surfaced to the workflow, which
    can switch to a local storyboard instead of stopping production.
    """
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""Build a complete short-form video package.

Topic: {topic}
Target duration: {duration} seconds
Language: {language}
Visual style: {style}

Return JSON in this exact shape:
{{
  "title": "A concise video title",
  "hook": "Opening hook",
  "total_duration": {duration},
  "language": {json.dumps(language)},
  "visual_style": {json.dumps(style)},
  "research_notes": ["Verified point and short explanation"],
  "fact_check_notes": ["Qualification or review note, if needed"],
  "sources": [{{"label": "Source name", "url": "https://..."}}],
  "scenes": [{{
    "scene_number": 1,
    "title": "Scene title",
    "duration_seconds": 6,
    "narration": "Spoken narration",
    "visual_description": "What the viewer sees",
    "animation_direction": "Frame-based movement instructions",
    "on_screen_text": "Short readable text",
    "transition": "Transition to the next scene",
    "visual_type": "device",
    "visual_plan": {{
      "subject": "The scene's main subject",
      "environment": "A quiet editorial technology setting",
      "perspective": "Three-quarter isometric technical view",
      "composition": "One clear subject with generous negative space",
      "lighting": "Soft warm studio light",
      "colour_palette": "Warm ivory, sage, charcoal, and amber",
      "background": "Quiet warm ivory background",
      "important_details": ["Details that explain the narration"],
      "required_layers": ["background", "main subject", "signal layer"],
      "camera_movement": "Slow camera push with gentle parallax",
      "image_prompt": "A cohesive technical editorial illustration ..."
    }},
    "blender_plan": {{
      "environment": "technical_bench",
      "objects": [{{"kind": "smartphone", "label": "Device and processor", "position": [0, 0, 0], "scale": 1, "motion": "open"}}],
      "camera_move": "dolly",
      "camera_focus": "smartphone processor",
      "camera_distance": 8,
      "camera_elevation": 24,
      "lighting": "warm_workbench",
      "effects": ["signal_pulse", "glow"],
      "transition": "camera_travel",
      "sound_effect": "soft_whoosh"
    }}
  }}],
  "ending": "Memorable closing line"
}}

Use four to seven scenes. For a microchip topic, return exactly seven scenes,
keep the first at six seconds, and follow the seven visual beats in the system
instructions. Cite only sources you are confident are real; if you
cannot confidently provide one, return an empty sources list and qualify the
relevant claims in fact_check_notes.
Use only these safe blender_plan values: environment technical_bench|silicon_micro_world|transistor_macro|signal_route|data_canyon|chip_stage; object kind smartphone|computer|board|processor|silicon|crystal|transistor|signal|binary|chip|sensor|robot|mechanical|generic; object motion idle|rise|rotate|pulse|switch|travel|open; camera_move dolly|orbit|pan|track|crane|macro|follow|pullback; lighting warm_workbench|cool_macro|signal_glow|balanced; effects signal_pulse|particles|glow|dust|none; transition camera_travel|match_move|light_wipe|scale_through|pullback; sound_effect soft_whoosh|pulse|switch|none. Keep object positions as three numeric local offsets within -12 and 12, and scales from 0.15 to 5."""

    prompt += "\nSelect a format that fits the topic. For fictional stories, focus on an immediate hook, rising tension, and a satisfying ending or twist. For factual explainers, provide concise research notes and trustworthy sources. Make each image prompt depict the exact scene in the requested visual style and audience context."
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.45,
            max_output_tokens=6000,
        ),
    )
    if not response.text:
        raise ValueError("Gemini returned an empty storyboard.")
    result = json.loads(response.text)
    if not isinstance(result, dict) or not isinstance(result.get("scenes"), list):
        raise ValueError("Gemini returned a storyboard with no scenes.")
    return result


def create_local_storyboard(topic: str, duration: int, language: str, style: str) -> dict:
    """Create a safe, reviewable fallback without making factual claims.

    The fallback remains renderable when Gemini is unavailable. For topics
    other than the bundled microchip example it deliberately uses a generic
    explanatory outline and flags research for human review.
    """
    lower_topic = topic.casefold()
    is_microchip = any(word in lower_topic for word in ("microchip", "processor", "cpu"))
    is_horror = "horror" in style.casefold() or any(word in lower_topic for word in ("ghost story", "horror story", "भूत", "डरावनी कहानी"))
    if is_horror:
        beats = [
            ("आधी रात का प्लेटफ़ॉर्म", "image", "मूसलाधार बारिश में एक अकेली भारतीय महिला सुनसान रेलवे प्लेटफ़ॉर्म पर उतरती है; पीछे जाती ट्रेन बिना आवाज़ गायब हो जाती है।", "रात के बारह बजे, मीरा की ट्रेन ऐसे स्टेशन पर रुकी जिसका नाम नक्शे में भी नहीं था।"),
            ("रुकी हुई घड़ी", "image", "पुरानी स्टेशन घड़ी 12:07 पर अटकी है; धुंध के पार पीली बत्तियाँ एक के बाद एक जलती हैं।", "घड़ी की सुइयाँ बारह बजकर सात मिनट पर अटकी थीं। लाउडस्पीकर फुसफुसाया—अगला स्टेशन, वही जगह।"),
            ("बिना चेहरे का टिकट चेकर", "image", "पुरानी काली वर्दी वाला टिकट चेकर छाते के नीचे खड़ा है; उसका चेहरा घनी परछाईं में छिपा है।", "एक टिकट चेकर उसके सामने आया। काली वर्दी, भीगे जूते… और चेहरे की जगह सिर्फ़ अँधेरा।"),
            ("खिड़की में कोई और", "image", "टूटी रेलगाड़ी की अँधेरी खिड़की में मीरा का प्रतिबिंब उसके पीछे खड़ा दिखता है, जबकि प्लेटफ़ॉर्म खाली है।", "मीरा भागी। तभी खिड़की में अपना अक्स देखा—वह उसके पीछे खड़ा था, मगर असली प्लेटफ़ॉर्म खाली था।"),
            ("दरवाज़े पर दस्तक", "image", "जंग लगे डिब्बे का दरवाज़ा अपने आप खुलता है; भीतर बैठे भीगे यात्री एक साथ सिर उठाते हैं।", "डिब्बे का दरवाज़ा अपने आप खुला। अंदर बैठे सारे यात्री एक साथ उसकी तरफ़ मुड़े—सबके चेहरे मीरा जैसे थे।"),
            ("अगला स्टेशन: घर", "image", "भोर से पहले घर के दरवाज़े के शीशे में मीरा के पीछे वही स्टेशन घड़ी दिखाई देती है।", "सुबह घर पहुँची तो माँ ने पूछा, इतनी देर कहाँ थी? मीरा ने पीछे देखा… और दरवाज़े के शीशे में वही स्टेशन घड़ी फिर बारह बजकर सात मिनट पर अटकी थी।"),
        ]
        note = "Original fictional horror story set around an Indian railway station."
        facts = []
    elif is_microchip:
        beats = [
            ("A Brain in Your Pocket", "device", "A smartphone opens to reveal its processor, clearly connected to the device.", "Inside your smartphone, a tiny processor coordinates the instructions that make each app work."),
            ("Silicon Starts as a Material", "transformation", "A refined silicon piece appears as the raw material used to make processor wafers.", "The processor begins with silicon, a material chosen because its electrical behaviour can be controlled."),
            ("A Crystal, Atom by Atom", "crystal", "A clear repeating silicon crystal lattice with a precise ordered structure.", "The silicon is formed into a highly ordered crystal so its electrical properties are predictable."),
            ("The Transistor Switch", "transistor", "A transistor cutaway shows source, gate, channel, and drain as a tiny switch.", "Patterns in silicon form transistors. A voltage at the gate controls whether current can pass through the channel."),
            ("Signals Through Circuits", "circuit", "Electrical pulses travel along distinct connected processor circuit paths.", "Billions of switches are linked by circuits, where electrical signals carry each operation from one part to another."),
            ("Bits Become Instructions", "binary", "Binary zeroes and ones illuminate in ordered groups beside a processor circuit.", "The processor represents information with two states, zero and one, then combines those bits into instructions and data."),
            ("The Complete Microchip", "chip", "A finished microchip is shown in a precise package with visible pins and a subtle processor core.", "Together, the material, transistors, and circuits form the complete microchip that powers the device."),
        ]
        note = "Offline fallback uses basic, widely established explanations; review sources before publication."
        facts = ["This storyboard was created locally because the Gemini API was unavailable; it does not include external citations."]
    else:
        beats = [
            ("The Big Question", "network", f"A clean title card introduces {topic} through an animated diagram.", f"What is really happening when we talk about {topic}?"),
            ("Start with the Basics", "crystal", f"A simple labeled model breaks {topic} into its main parts.", f"Start with the basic idea: {topic} is easier to understand when we look at its parts."),
            ("How the Pieces Connect", "circuit", "A diagram connects the pieces with a clear flow of information.", "The important part is how those pieces interact and pass information along."),
            ("What Changes", "energy", "A before-and-after comparison shows the effect of the process.", "Once the process is underway, the input is transformed into a useful result."),
            ("Why It Matters", "device", "A real-world device appears with a concise closing takeaway.", "That is the core idea. For precise claims about this topic, verify the details with reliable sources."),
        ]
        note = "Offline fallback is a general explanatory outline, not topic-specific research. Verify facts before publication."
        facts = ["External research was unavailable; this draft intentionally avoids specific numerical or historical claims."]

    remaining = duration - 6
    weights = [6, *([remaining / (len(beats) - 1)] * (len(beats) - 1))]
    scenes = []
    for index, (title, visual_type, visual, narration) in enumerate(beats):
        scene_duration = 6 if index == 0 else max(4, round(weights[index]))
        scenes.append({
            "scene_number": index + 1,
            "title": title,
            "duration_seconds": scene_duration,
            "narration": narration,
            "visual_description": visual,
            "animation_direction": "Use a slow camera push, frame-based object motion, and a soft golden signal pulse.",
            "on_screen_text": title.upper(),
            "transition": "A warm light sweep carries the viewer into the next scene.",
            "visual_type": visual_type,
            "visual_plan": {
                "subject": visual,
                "environment": "A quiet editorial technology studio",
                "perspective": "Three-quarter isometric technical view",
                "composition": "One readable subject centered with generous negative space",
                "lighting": "Soft warm studio light with small amber highlights",
                "colour_palette": style,
                "background": "Warm ivory paper with restrained sage accents",
                "important_details": [title, visual],
                "required_layers": ["background", "main subject", "signal or detail layer"],
                "camera_movement": "Slow push with a small lateral drift",
            },
        })

    # Assign exact integer durations that sum to the requested duration.
    assigned = sum(scene["duration_seconds"] for scene in scenes[:-1])
    scenes[-1]["duration_seconds"] = duration - assigned
    return {
        "title": "How a Microchip Works" if is_microchip else ("प्लेटफ़ॉर्म शून्य" if is_horror else f"A Clear Look at {topic}"),
        "hook": scenes[0]["narration"],
        "total_duration": duration,
        "language": language,
        "visual_style": style,
        "research_notes": [note],
        "fact_check_notes": facts,
        "sources": MICROCHIP_SOURCES if is_microchip else [],
        "scenes": scenes,
        "ending": scenes[-1]["narration"],
        "generation_mode": "local-fallback",
    }
