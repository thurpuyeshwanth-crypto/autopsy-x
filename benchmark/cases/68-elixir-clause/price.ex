defmodule Price do
  def format(cents) when is_integer(cents), do: cents / 100
end
