"""Small stand-ins for the real data and models, so the whole pipeline runs in CI without a GPU
or the Hugging Face Hub: synthetic human and AI programs, and tiny randomly initialised
models of the three real architectures with a tokenizer trained on the spot."""

import random
from pathlib import Path

from labdetect.common import AI, HUMAN

HUMAN_PY = """n=int(input())
a=list(map(int,input().split()))
s=0
for i in range(n):
    if a[i]%2==0:
        s+=a[i]
    else:
        s-={k}
x=s*{k}
if x>100:
    print(x)
else:
    print(s)
"""
AI_PY = """def solve_problem_{k}() -> None:
    number_of_values = int(input())
    values = list(map(int, input().split()))
    running_total = 0
    for current_value in values[:number_of_values]:
        if current_value % 2 == 0:  # Only even numbers count
            running_total += current_value
        else:
            running_total -= {k}
    print(running_total * {k})


if __name__ == "__main__":
    solve_problem_{k}()
"""
HUMAN_CPP = """#include<bits/stdc++.h>
using namespace std;
int main(){{
    int n;cin>>n;
    long long s=0;
    for(int i=0;i<n;i++){{
        int x;cin>>x;
        if(x%{k}==0) s+=x;
        else s-=1;
    }}
    cout<<s<<endl;
    return 0;
}}
"""
AI_CPP = """#include <iostream>
#include <vector>

// Compute the filtered sum of the input values
long long computeFilteredSum(const std::vector<int>& values) {{
    long long totalSum = 0;
    for (const int value : values) {{
        if (value % {k} == 0) {{
            totalSum += value;
        }} else {{
            totalSum -= 1;
        }}
    }}
    return totalSum;
}}

int main() {{
    int count;
    std::cin >> count;
    std::vector<int> values(count);
    for (int& value : values) {{
        std::cin >> value;
    }}
    std::cout << computeFilteredSum(values) << std::endl;
    return 0;
}}
"""


def filler(rng: random.Random, lang: str, label: int) -> str:
    """A few random statements, so the programs aren't near duplicates of each other."""
    words = ["alpha", "beta", "gamma", "delta", "eps", "zeta", "theta", "kappa", "omega"]
    out = []
    for _ in range(rng.randint(3, 8)):
        name = (
            "_".join(rng.sample(words, 2))
            if label == AI
            else rng.choice("xyzuvw") + str(rng.randint(0, 99))
        )
        value = rng.randint(0, 999)
        out.append(
            f"{name} = {value} * {rng.randint(1, 50)} + {rng.randint(0, 9)}"
            if lang == "python"
            else f"int {name} = {value} * {rng.randint(1, 50)};"
        )
    if lang == "cpp":
        return (
            "void extra" + str(rng.randint(0, 9999)) + "() {\n    " + "\n    ".join(out) + "\n}\n"
        )
    return "\n".join(out) + "\n"


def programs(count: int, seed: int, source: str) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(count):
        k = rng.randint(2, 10_000)
        label = i % 2
        lang = "python" if rng.random() < 0.5 else "cpp"
        template = {
            (HUMAN, "python"): HUMAN_PY,
            (AI, "python"): AI_PY,
            (HUMAN, "cpp"): HUMAN_CPP,
            (AI, "cpp"): AI_CPP,
        }[(label, lang)]
        code = template.format(k=k) + filler(rng, lang, label)
        if label == AI and rng.random() < 0.3:
            code = f"Here is the solution:\n```{lang}\n{code}```\nThis works in O(n)."
        rows.append(
            {
                "code": code,
                "label": label,
                "language": lang,
                "source": source,
                "generator": "human"
                if label == HUMAN
                else rng.choice(["Qwen2.5-Coder-7B", "gpt-4o", "CodeLlama-7b"]),
                "problem": f"{source}:p{k % 97}",
            }
        )
    # CoDET-M4 calls GPT-4o just "gpt": name every other one that way (no extra random draws,
    # so the rest of the data stays the same)
    for n, row in enumerate(r for r in rows if r["generator"] == "gpt-4o"):
        if n % 2:
            row["generator"] = "gpt"
    return rows


def tokenizer(folder: Path):
    from tokenizers import Tokenizer, models, pre_tokenizers, processors, trainers
    from transformers import PreTrainedTokenizerFast

    texts = [r["code"] for r in programs(400, 1, "x")]
    raw = Tokenizer(models.BPE(unk_token="<unk>"))
    raw.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    raw.train_from_iterator(
        texts, trainers.BpeTrainer(vocab_size=600, special_tokens=["<s>", "<pad>", "</s>", "<unk>"])
    )
    raw.post_processor = processors.TemplateProcessing(
        single="<s> $A </s>", special_tokens=[("<s>", 0), ("</s>", 2)]
    )
    fast = PreTrainedTokenizerFast(
        tokenizer_object=raw,
        bos_token="<s>",
        eos_token="</s>",
        pad_token="<pad>",
        unk_token="<unk>",
        model_input_names=["input_ids", "attention_mask"],
    )
    fast.save_pretrained(folder)
    return fast


def model(kind: str, folder: Path) -> Path:
    """A tiny random model of the same class as the real candidate, saved like a Hub repo."""
    from transformers import (
        ModernBertConfig,
        ModernBertForSequenceClassification,
        Qwen2Config,
        Qwen2ForSequenceClassification,
        RobertaConfig,
        RobertaForSequenceClassification,
    )

    folder.mkdir(parents=True, exist_ok=True)
    tok = tokenizer(folder)
    common = dict(
        vocab_size=len(tok),
        hidden_size=32,
        num_hidden_layers=2,
        num_attention_heads=2,
        intermediate_size=64,
        num_labels=2,
        pad_token_id=tok.pad_token_id,
    )
    if kind == "unixcoder":
        net = RobertaForSequenceClassification(RobertaConfig(max_position_embeddings=600, **common))
    elif kind == "modernbert":
        net = ModernBertForSequenceClassification(
            ModernBertConfig(
                max_position_embeddings=600,
                global_attn_every_n_layers=2,
                local_attention=64,
                bos_token_id=0,
                eos_token_id=2,
                cls_token_id=0,
                sep_token_id=2,
                **common,
            )
        )
    else:
        net = Qwen2ForSequenceClassification(
            Qwen2Config(num_key_value_heads=1, max_position_embeddings=600, **common)
        )
    net.save_pretrained(folder)
    return folder
