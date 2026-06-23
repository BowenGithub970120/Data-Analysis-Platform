import sys
import os
sys.path.insert(0, os.path.abspath('.'))

import numpy as np
import pandas as pd
from backend.services.market_insight.models import choose_candidate_models

import logging
logging.basicConfig(level=logging.ERROR)

def main():
    np.random.seed(42)
    dates = pd.date_range('2020-01-01', periods=60, freq='M')
    # a seasonal + trend + noise series
    target = np.linspace(100, 200, 60) + 20 * np.sin(2 * np.pi * np.arange(60) / 12) + np.random.randn(60) * 5
    
    exog1 = np.linspace(50, 100, 60) + np.random.randn(60) * 5
    exog2 = np.random.randn(60) * 10
    
    df = pd.DataFrame({
        'date': dates,
        'total_import': target,
        'exog_var1': exog1,
        'exog_var2': exog2
    })
    
    runtime_config = {
        'target_col': 'total_import',
        'min_train_size': 24,
        'selected_feature_columns': ['exog_var1', 'exog_var2'],
        'model_params': {}
    }
    
    candidates = choose_candidate_models(df, runtime_config)
    print("Successful candidates:")
    for k in candidates.keys():
        print(f" - {k}")
        
    print("\nFailed models:")
    from backend.services.market_insight.models import get_last_failed_models
    print(get_last_failed_models())

if __name__ == '__main__':
    main()