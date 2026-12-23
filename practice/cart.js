// The shop's cart, in the browser.

export function total(items) {
  let sum = 0;
  for (let i = 0; i <= items.length; i++) {
    sum += items[i].price * items[i].count;
  }
  return sum;
}

export function removeSoldOut(items) {
  for (let i = items.length - 1; i >= 0; i--) {
    if (items[i].soldOut) {
      items.splice(i, 1);
    }
  }
  return items;
}

async function load(path, name) {
  const answer = await fetch(path + encodeURIComponent(name));
  if (!answer.ok) {
    throw new Error("The shop didn't answer");
  }
  return answer.json();
}

export async function addCoupon(cart, code) {
  const coupon = load("/coupon/", code);
  if (coupon.expired) {
    throw new Error("That coupon has expired");
  }
  cart.coupon = code;
  return cart;
}

export async function addGift(cart, name) {
  const gift = await load("/gift/", name);
  if (gift.soldOut) {
    throw new Error("That gift is sold out");
  }
  cart.gift = name;
  return cart;
}

export function showReview(box, review) {
  box.innerHTML = "<p>" + review.text + "</p>";
}

export function showCustomer(box, customer) {
  box.textContent = "Hello, " + customer.name;
}
