function depth(node) {
  return 1 + depth(node.parent || node)
}

depth({})
