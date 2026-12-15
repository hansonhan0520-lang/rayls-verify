# pragma version 0.4.3
# Delivery versus payment for two ERC-20s: the seller posts an offer, the buyer accepts it, and both legs move in
# one transaction or not at all. Mirrors the Swap template that ships with Canton. Test use only.
from ethereum.ercs import IERC20

struct Offer:
    seller: address
    buyer: address
    asset: address
    asset_amount: uint256
    cash: address
    cash_amount: uint256
    open: bool

event Offered:
    id: indexed(uint256)
    seller: indexed(address)
    buyer: indexed(address)

event Settled:
    id: indexed(uint256)
    seller: indexed(address)
    buyer: indexed(address)

offers: public(HashMap[uint256, Offer])
count: public(uint256)


@external
def offer(buyer: address, asset: address, asset_amount: uint256, cash: address, cash_amount: uint256) -> uint256:
    self.count += 1
    self.offers[self.count] = Offer(seller=msg.sender, buyer=buyer, asset=asset, asset_amount=asset_amount, cash=cash, cash_amount=cash_amount, open=True)
    log Offered(id=self.count, seller=msg.sender, buyer=buyer)
    return self.count


@external
def accept(id: uint256):
    o: Offer = self.offers[id]
    assert o.open, "not open"
    assert msg.sender == o.buyer, "only the buyer"
    self.offers[id].open = False
    assert extcall IERC20(o.asset).transferFrom(o.seller, o.buyer, o.asset_amount)
    assert extcall IERC20(o.cash).transferFrom(o.buyer, o.seller, o.cash_amount)
    log Settled(id=id, seller=o.seller, buyer=o.buyer)
