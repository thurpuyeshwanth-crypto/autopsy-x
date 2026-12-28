package main

type User struct{ Name string }

func find(id int) *User {
	return nil
}

func main() {
	user := find(7)
	println(user.Name)
}
