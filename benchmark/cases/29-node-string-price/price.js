function format(price) {
  return price.toFixed(2)
}

format(JSON.parse('{"price": "12.5"}').price)
