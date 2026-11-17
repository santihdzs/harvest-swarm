# scenario families

each family is a field generator spec plus a fleet. seeds pick the instance.
seed ranges are fixed by role so no test instance is ever trained on:

| role | seeds |
|---|---|
| training (learning, gp evolution) | 0 - 9999 |
| validation (model selection) | 20000 - 20019 |
| test (all reported tables) | 10000 - 10019 |

`train_*` families are seen in training, `holdout_*` families never are.
