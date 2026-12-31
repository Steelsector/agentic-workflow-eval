def transfer(conn, source, destination, amount):
    if amount <= 0:
        raise ValueError('amount must be positive')
    with conn:
        debit = conn.execute('UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?', (amount, source, amount))
        if debit.rowcount != 1:
            raise ValueError('missing source or insufficient funds')
        credit = conn.execute('UPDATE accounts SET balance = balance + ? WHERE id = ?', (amount, destination))
        if credit.rowcount != 1:
            raise ValueError('missing destination')
