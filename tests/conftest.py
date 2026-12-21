import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if "streamlit" not in sys.modules:
    st_stub = types.ModuleType("streamlit")
    def _cache_data(*args, **kwargs):
        def _deco(fn):
            return fn
        return _deco
    st_stub.cache_data = _cache_data
    st_stub.secrets = {}
    st_stub.session_state = {}
    st_stub.fragment = lambda fn: fn
    sys.modules["streamlit"] = st_stub
