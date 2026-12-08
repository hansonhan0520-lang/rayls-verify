# pragma version ~=0.4.3
# Minimal deposit token used only for the private-EVM visibility experiment.
# One issuer mints; holders transfer. Two decimals, like a bank balance.

event Transfer:
    sender: indexed(address)
    receiver: indexed(address)
    amount: uint256

balanceOf: public(HashMap[address, uint256])
totalSupply: public(uint256)
issuer: public(address)
name: public(String[40])
symbol: public(String[8])
decimals: public(uint8)


@deploy
def __init__(_name: String[40], _symbol: String[8]):
    self.name = _name
    self.symbol = _symbol
    self.decimals = 2
    self.issuer = msg.sender


@external
def mint(_to: address, _amount: uint256):
    assert msg.sender == self.issuer, "only issuer"
    self.balanceOf[_to] += _amount
    self.totalSupply += _amount
    log Transfer(sender=empty(address), receiver=_to, amount=_amount)


@external
def transfer(_to: address, _amount: uint256) -> bool:
    self.balanceOf[msg.sender] -= _amount
    self.balanceOf[_to] += _amount
    log Transfer(sender=msg.sender, receiver=_to, amount=_amount)
    return True
