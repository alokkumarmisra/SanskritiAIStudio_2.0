import shutil, wave
import pytest
from app.source_intake import verify_file, metadata_for

def test_wav_registration_and_metadata(tmp_path):
 if not shutil.which('ffprobe'):pytest.skip('FFprobe unavailable on this machine')
 p=tmp_path/'voice.wav'
 with wave.open(str(p),'wb') as f:
  f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b'\0\0'*800)
 raw=p.read_bytes();assert verify_file('.wav',raw,p)=='audio/wav'
 text,meta,refs=metadata_for(p,'.wav',raw)
 assert text=='' and meta['format']['duration']=='0.100000' and meta['streams'][0]['codec_type']=='audio'

