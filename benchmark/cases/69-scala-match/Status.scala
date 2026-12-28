object Status {
  def label(code: Int): String = code match {
    case 200 => "ok"
    case 404 => "missing"
  }
}
