/*
 ** Author: Santosh Kumar Dash
 ** Author URL: http://santoshdash.epizy.com/
 ** Github URL: https://github.com/quintuslabs/fashion-cube
 */

import React, { Component } from "react";
import PropTypes from "prop-types";

class MobileMenu extends Component {
  constructor(props) {
    super(props);
    this.state = {};
  }
  render() {
    return (
      <div
        className={
          this.props.activeClass ? "hamburger_menu active" : "hamburger_menu"
        }
      >
        <div className="hamburger_close" onClick={this.props.onClose}>
          <i className="fa fa-times" aria-hidden="true"></i>
        </div>
        <div className="hamburger_menu_content text-right">
          <ul className="menu_top_nav">
            <li className="menu_item has-children">
              <a href="#">
                usd
                <i className="fa fa-angle-down"></i>
              </a>
              <ul className="menu_selection">
                <li>
                  <a href="#">cad</a>
                </li>
                <li>
                  <a href="#">aud</a>
                </li>
                <li>
                  <a href="#">eur</a>
                </li>
                <li>
                  <a href="#">gbp</a>
                </li>
              </ul>
            </li>
            <li className="menu_item has-children">
              <a href="#">
                Français
                <i className="fa fa-angle-down"></i>
              </a>
              <ul className="menu_selection">
                <li>
                  <a href="#">Anglais</a>
                </li>
                <li>
                  <a href="#">Italien</a>
                </li>
                <li>
                  <a href="#">Allemand</a>
                </li>
                <li>
                  <a href="#">Espagnol</a>
                </li>
              </ul>
            </li>
            <li className="menu_item has-children">
              <a href="#">
                Mon Compte
                <i className="fa fa-angle-down"></i>
              </a>
              <ul className="menu_selection">
                <li>
                  <a href="#">
                    <i className="fa fa-sign-in" aria-hidden="true"></i>Se connecter
                  </a>
                </li>
                <li>
                  <a href="#">
                    <i className="fa fa-user-plus" aria-hidden="true"></i>
                    S'inscrire
                  </a>
                </li>
              </ul>
            </li>
            <li className="menu_item">
              <a href="#">accueil</a>
            </li>
            <li className="menu_item">
              <a href="#">boutique</a>
            </li>
            <li className="menu_item">
              <a href="#">promotions</a>
            </li>
            <li className="menu_item">
              <a href="#">pages</a>
            </li>
            <li className="menu_item">
              <a href="#">blog</a>
            </li>
            <li className="menu_item">
              <a href="#">contact</a>
            </li>
          </ul>
        </div>
      </div>
    );
  }
}
MobileMenu.propTypes = {
  activeClass: PropTypes.bool,
  onClose: PropTypes.func,
};

export default MobileMenu;
