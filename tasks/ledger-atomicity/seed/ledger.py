def transfer(conn, source, destination, amount):
    conn.execute('UPDATE accounts SET balance = balance - ? WHERE id = ?', (amount, source))
    conn.commit()
    conn.execute('UPDATE accounts SET balance = balance + ? WHERE id = ?', (amount, destination))
    conn.commit()
