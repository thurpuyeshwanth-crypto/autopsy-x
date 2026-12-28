const fs = require('fs')

function loadPolicy() {
  return fs.readFileSync('/etc/app/policy.yaml', 'utf8')
}

loadPolicy()
