import json
with open(r'C:\Users\matti\.gemini\antigravity\brain\0017042a-a47a-4ee3-bebc-f160ad152288\.system_generated\logs\transcript.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        if 'CM7522' in line:
            obj = json.loads(line)
            print(f"[{obj.get('type')}] {str(obj.get('content'))[:150]}")
