// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract Vault {
    address public owner;
    uint256 public limit = 10 ether;
    mapping(address => uint256) public savings;
    mapping(address => uint256) public rewards;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "not the owner");
        _;
    }

    function save() external payable {
        require(msg.value <= limit, "too much at once");
        savings[msg.sender] += msg.value;
    }

    function addReward(address who) external payable onlyOwner {
        rewards[who] += msg.value;
    }

    function withdrawSavings() external {
        uint256 amount = savings[msg.sender];
        (bool sent, ) = msg.sender.call{value: amount}("");
        require(sent, "not sent");
        savings[msg.sender] = 0;
    }

    function claimReward() external {
        uint256 amount = rewards[msg.sender];
        rewards[msg.sender] = 0;
        (bool sent, ) = msg.sender.call{value: amount}("");
        require(sent, "not sent");
    }

    function changeOwner(address next) external {
        owner = next;
    }

    function changeLimit(uint256 next) external onlyOwner {
        limit = next;
    }
}
