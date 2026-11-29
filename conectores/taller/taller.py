# CEREBRO · TALLER PROPIO (Ediciones Guizar): modelos de código abierto corriendo en NUESTRA máquina de Kaggle.
# Sin cuentas, sin llaves y sin cuotas de terceros: el modelo se descarga y corre aquí mismo.
# Cada herramienta vive en su propio entorno Python 3.11 (uv) para que sus librerías no choquen.
# Uso dentro de un cuaderno de Kaggle:
#   exec(urllib.request.urlopen(RAW + "conectores/taller/taller.py").read().decode())
#   voz("Hola niños", "/kaggle/working/voz.wav")            # Kokoro, español (CPU, ~40 s con descarga)
#   quitar_fondo("dibujo.jpg", "/kaggle/working/sin.png")   # BiRefNet (CPU, ~80 s con descarga)
# Licencias (para vender): Kokoro Apache-2.0, BiRefNet MIT, Chatterbox MIT, Wan 2.2 Apache-2.0, ACE-Step Apache-2.0.
# NO usar para vender: MusicGen y F5-TTS (sus pesos son de uso NO comercial).
import subprocess, sys, os, json, textwrap

_ENTORNOS = {
    "kokoro": "'kokoro>=0.9.4' soundfile pip",
    "birefnet": "torch torchvision --index-url https://download.pytorch.org/whl/cpu && uv pip install -q --python /tmp/v_birefnet/bin/python transformers timm kornia einops pillow",
    "chatterbox": "chatterbox-tts 'setuptools<81'",
}

def _python(nombre):
    v = f"/tmp/v_{nombre}"
    if not os.path.exists(f"{v}/bin/python"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"], check=False)
        if nombre == "kokoro": subprocess.run("apt-get -qq update && apt-get -qq install -y espeak-ng > /dev/null", shell=True)
        subprocess.run(f"uv venv -q -p 3.11 {v} && uv pip install -q --python {v}/bin/python {_ENTORNOS[nombre]}", shell=True, check=True)
    return f"{v}/bin/python"

def _correr(nombre, codigo, **datos):
    r = subprocess.run([_python(nombre), "-c", "import json,sys; D=json.loads(sys.argv[1])\n" + textwrap.dedent(codigo), json.dumps(datos)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(f"{nombre}: {r.stderr[-600:]}")
    return datos.get("salida")

def voz(texto, salida, voz_id="ef_dora", velocidad=1.0):
    """Narración en español con Kokoro. Voces: ef_dora (mujer), em_alex / em_santa (hombre)."""
    return _correr("kokoro", '''
        from kokoro import KPipeline; import soundfile as sf, numpy as np
        p = KPipeline(lang_code="e")
        sf.write(D["salida"], np.concatenate([a for _, _, a in p(D["texto"], voice=D["voz"], speed=D["vel"])]), 24000)
    ''', texto=texto, salida=salida, voz=voz_id, vel=velocidad)

def quitar_fondo(imagen, salida):
    """PNG con fondo transparente (BiRefNet)."""
    return _correr("birefnet", '''
        import torch; from PIL import Image; from torchvision import transforms
        from transformers import AutoModelForImageSegmentation
        m = AutoModelForImageSegmentation.from_pretrained("ZhengPeng7/BiRefNet", trust_remote_code=True).float().eval()
        im = Image.open(D["imagen"]).convert("RGB")
        t = transforms.Compose([transforms.Resize((1024, 1024)), transforms.ToTensor(), transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])])
        with torch.no_grad(): pred = m(t(im).unsqueeze(0))[-1].sigmoid()[0, 0]
        im.putalpha(transforms.ToPILImage()(pred).resize(im.size)); im.save(D["salida"])
    ''', imagen=imagen, salida=salida)

def voz_clonada(texto, referencia_wav, salida):
    """Lee el texto con la MISMA voz del audio de referencia (Chatterbox multilingüe, MIT). En prueba."""
    return _correr("chatterbox", '''
        import torchaudio as ta
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        m = ChatterboxMultilingualTTS.from_pretrained(device="cuda" if __import__("torch").cuda.is_available() else "cpu")
        ta.save(D["salida"], m.generate(D["texto"], language_id="es", audio_prompt_path=D["ref"]), m.sr)
    ''', texto=texto, ref=referencia_wav, salida=salida)
