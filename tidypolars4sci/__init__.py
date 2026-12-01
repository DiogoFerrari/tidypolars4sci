try:
    from importlib.metadata import version
    __version__ = version("tidypolars4sci")
except:
    __version__ = ""


from .io import *
from .funs import *
from .helpers import *
from .lubridate import as_date, make_date, mday, quarter, wday, week, yday, year
from .reexports import *
from .stringr import *
from .stats import *
from .tibble_df import * 
from .type_conversion import *
from .utils import *

# __all__ = (
#     io.__all__ +
#     tibble_df.__all__ +
#     reexports.__all__  +
#     helpers.__all__  +
#     stats.__all__  +
#     type_conversion.__all__  +
#     funs.__all__  
# )

API_labels = {
    'io'             : "Read Files",
    "tibble_df"      : 'Tibble',
    'stats'          : "Summary Statistics",
    'funs'           : "Special Functions",
    'helpers'        : "Helpers",
    'type_conversion': 'Type Conversion',
}


