"""Optional GPU evaluator for a local PEFT adapter and its matching base.
Always review the checkpoint's license. This script never publishes data.
"""
import argparse, hashlib, platform
from querysaathi import ROOT, read, write, json, evaluate
def main():
    import torch, peft, transformers
    from transformers import AutoTokenizer, Qwen3_5ForCausalLM, Qwen3_5ForConditionalGeneration
    from safetensors import safe_open
    from pathlib import Path
    from peft import PeftModel, PeftConfig
    ap=argparse.ArgumentParser()
    ap.add_argument('adapter',help='Directory with adapter_config.json and .safetensors')
    ap.add_argument('--base',help='Override base with matching local directory or HF ID')
    ap.add_argument('--revision',help='Pin the base model commit')
    ap.add_argument('--device',default='cuda' if torch.cuda.is_available() else 'cpu')
    opt=ap.parse_args()
    cfg=PeftConfig.from_pretrained(opt.adapter,local_files_only=True)
    base=opt.base or cfg.base_model_name_or_path
    if not base: ap.error('Specify --base')
    adapter_path=Path(opt.adapter)/'adapter_model.safetensors'
    if not adapter_path.is_file():ap.error('Expected adapter_model.safetensors. For other exports use predictions JSONL.')
    with safe_open(str(adapter_path),framework="pt",device="cpu") as file:
        keys=[k for k in file.keys() if "lora_" in k]
    if not keys:ap.error('No LoRA weights detected in the checkpoint')
    model_type=Qwen3_5ForConditionalGeneration if any('.language_model.' in k for k in keys) else Qwen3_5ForCausalLM
    rev=opt.revision or getattr(cfg,'revision',None)
    tok=AutoTokenizer.from_pretrained(base,revision=rev,trust_remote_code=False)
    if not tok.chat_template:ap.error('Need a chat model with a documented template')
    lm=model_type.from_pretrained(base,revision=rev,trust_remote_code=False,
        use_safetensors=True,dtype='auto').to(opt.device).eval()
    torch.manual_seed(42)
    prompts=read('data/prompts.jsonl')
    def run(model,name):
        answers=[]
        for item in prompts:
            text=tok.apply_chat_template([dict(role='user',content=item['prompt'])],tokenize=False,add_generation_prompt=True,enable_thinking=False)
            x=tok(text,return_tensors='pt',add_special_tokens=False).to(opt.device)
            with torch.inference_mode():
                y=model.generate(**x,do_sample=False,num_beams=1,max_new_tokens=384,pad_token_id=tok.eos_token_id)
            ans=tok.decode(y[0,x.input_ids.size(1):],skip_special_tokens=True).strip()
            answers.append({'id':item['id'],'answer':ans})
            print(name,item['id'],flush=True)
        path='results/'+name+'.jsonl';write(path,answers)
        report=evaluate(path)
        (ROOT/'results'/(name+'.report.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(name,report['metrics'])
    meta=dict(architecture=model_type.__name__,enable_thinking=False,base=base,revision=getattr(lm.config,'_commit_hash',None) or rev,torch=torch.__version__,transformers=transformers.__version__,peft=peft.__version__,python=platform.python_version(),device=opt.device,decoding='greedy 384 new tokens',prompt_sha256=hashlib.sha256((ROOT/'data/prompts.jsonl').read_bytes()).hexdigest())
    (ROOT/'results/run.json').write_text(json.dumps(meta,indent=2))
    run(lm,'base')
    tuned=PeftModel.from_pretrained(lm,opt.adapter,local_files_only=True,use_safetensors=True).eval()
    loaded=[name for name,_ in tuned.named_parameters() if 'lora_' in name]
    if not loaded: raise ValueError('No adapter parameters attached')
    run(tuned,'adapted')
if __name__=='__main__':main()
