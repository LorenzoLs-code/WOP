import json

import argparse
parser = argparse.ArgumentParser()

parser.add_argument("target", type=str, help="the language you want to update/translate")
parser.add_argument("--email", type=str, default="None", help="your E-Mail addres (Optional for a bigger limit)")
args = parser.parse_args()

with open("src/resources/lang/en.json", "r", encoding="utf-8") as f:
    src_lang: dict[str, dict[int, str]] = json.load(f) or {}

with open(f"src/resources/lang/{args.target}.json", "r", encoding="utf-8") as f:
    target_lang: dict[str, dict[int, str]] = json.load(f) or {}

for C, Qs in src_lang.items():
    target_lang_C = target_lang[C]

    missing_tranzlations: dict[int, str] = {}
    for index in Qs:
        if index not in target_lang_C:
            # missing tranzlation step ("Qs[index]" needs to be trantlated)
            missing_tranzlations[index] = Qs[index]
    
    target_lang[C].extend(missing_tranzlations)

with open(f"src/resources/lang/{args.target}.json", "w", encoding="utf-8") as f:
    json.dump(target_lang, f, indent=2, ensure_ascii=False)
            
