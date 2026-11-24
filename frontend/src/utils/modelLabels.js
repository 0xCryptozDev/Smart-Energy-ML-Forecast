const LABELS = [
  [/hist[_-]?gradient[_-]?boosting/i, 'Histogram Gradient Boosting'],
  [/extra[_-]?trees/i, 'Extra Trees'],
  [/random[_-]?forest|randomforest/i, 'Random Forest'],
  [/xgboost/i, 'XGBoost'],
  [/gradient[_-]?boosting/i, 'Gradient Boosting'],
  [/linear/i, 'Linear Regression'],
]

export function friendlyModelName(value) {
  if (!value) return 'ไม่ระบุโมเดล'

  const names = String(value)
    .split('|')
    .flatMap((part) =>
      LABELS.filter(([pattern]) => pattern.test(part)).map(([, label]) => label)
    )

  return [...new Set(names)].join(' + ') || 'โมเดล ML'
}

