// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @notice BFE educational prototype. Records traceability; does not handle real payments.
contract AgriSupplyChain {
    struct Batch {
        string batchId;
        string crop;
        uint256 quantityMilliUnits;
        string farmer;
        address registeredBy;
        string currentOwner;
        bytes32 metadataHash;
        bool exists;
        bool delivered;
        uint256 createdAt;
    }
    mapping(string => Batch) private batches;
    mapping(string => address) public lastUpdater;
    event BatchRegistered(string indexed batchId, string crop, string farmer, address indexed registeredBy, bytes32 metadataHash);
    event BatchTransferred(string indexed batchId, string newOwner, address indexed updatedBy);
    event DeliveryConfirmed(string indexed batchId, address indexed confirmedBy, uint256 timestamp);

    function registerBatch(string calldata batchId, string calldata crop, uint256 quantityMilliUnits, string calldata farmer, bytes32 metadataHash) external {
        require(bytes(batchId).length > 0, "Batch ID required");
        require(!batches[batchId].exists, "Batch already exists");
        require(quantityMilliUnits > 0, "Quantity must be positive");
        batches[batchId] = Batch(batchId,crop,quantityMilliUnits,farmer,msg.sender,farmer,metadataHash,true,false,block.timestamp);
        lastUpdater[batchId] = msg.sender;
        emit BatchRegistered(batchId,crop,farmer,msg.sender,metadataHash);
    }
    function transferBatch(string calldata batchId, string calldata newOwner) external {
        Batch storage b=batches[batchId];
        require(b.exists, "Unknown batch");
        require(!b.delivered, "Already delivered");
        require(bytes(newOwner).length > 0, "New owner required");
        // For a lab prototype, only the registering wallet or most recent updater may transfer.
        require(msg.sender == b.registeredBy || msg.sender == lastUpdater[batchId], "Not authorized");
        b.currentOwner=newOwner; lastUpdater[batchId]=msg.sender;
        emit BatchTransferred(batchId,newOwner,msg.sender);
    }
    function confirmDelivery(string calldata batchId) external {
        Batch storage b=batches[batchId];
        require(b.exists, "Unknown batch");
        require(!b.delivered, "Already delivered");
        require(msg.sender == b.registeredBy || msg.sender == lastUpdater[batchId], "Not authorized");
        b.delivered=true; lastUpdater[batchId]=msg.sender;
        emit DeliveryConfirmed(batchId,msg.sender,block.timestamp);
    }
    function getBatch(string calldata batchId) external view returns (string memory,string memory,uint256,string memory,string memory,bytes32,bool,uint256) {
        Batch storage b=batches[batchId]; require(b.exists,"Unknown batch");
        return (b.batchId,b.crop,b.quantityMilliUnits,b.farmer,b.currentOwner,b.metadataHash,b.delivered,b.createdAt);
    }
}
